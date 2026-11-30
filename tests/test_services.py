"""End-to-end unit tests for QnaGen service modules."""

import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import pymupdf
from streamlit.testing.v1 import AppTest

from services.paper_patterns import PAPER_PATTERNS
from services.pdf_builder import ExamHeader, PDF_LAYOUT_VERSION, build_pdfs
from services.pdf_extractor import PDFInputError, PDFPageLimitError, extract_pdf_text
from services.question_generator import GenerationError, generate_questions, resolve_llm_target
from services.text_preprocessor import chunk_text, clean_text, select_study_chunks
from services.validator import ValidationError, question_keys, validate_batch


def _make_sample_pdf(pages: list[str]) -> bytes:
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


class PdfExtractorTests(unittest.TestCase):
    def test_extracts_text_and_page_count(self) -> None:
        raw = _make_sample_pdf(["Page one neural networks overview.", "Page two backpropagation notes."])
        text, count = extract_pdf_text(raw, max_file_mb=5, remaining_pages=10)
        self.assertEqual(count, 2)
        self.assertIn("neural networks", text)
        self.assertIn("backpropagation", text)

    def test_rejects_page_budget_exceeded(self) -> None:
        raw = _make_sample_pdf(["Page 1", "Page 2", "Page 3"])
        with self.assertRaises(PDFPageLimitError):
            extract_pdf_text(raw, max_file_mb=5, remaining_pages=2)

    def test_rejects_invalid_pdf_bytes(self) -> None:
        with self.assertRaises(PDFInputError):
            extract_pdf_text(b"not-a-pdf", max_file_mb=5, remaining_pages=10)


class TextPreprocessorTests(unittest.TestCase):
    def test_clean_and_chunk_text(self) -> None:
        dirty = "Line one\r\n\r\n\r\nLine   two\t\twith spaces.\x00"
        cleaned = clean_text(dirty)
        self.assertEqual(cleaned, "Line one\n\nLine two with spaces.")
        chunks = chunk_text("Word " * 100, chunk_chars=120)
        self.assertTrue(len(chunks) > 1)
        self.assertTrue(all(len(c) <= 120 for c in chunks))

    def test_select_study_chunks_downsamples_across_docs(self) -> None:
        doc_a = [f"A{i}" for i in range(6)]
        doc_b = [f"B{i}" for i in range(6)]
        selected, sampled = select_study_chunks([doc_a, doc_b], max_chunks=4, chunk_chars=100)
        self.assertTrue(sampled)
        self.assertEqual(len(selected), 4)
        self.assertTrue(any(item.startswith("A") for item in selected))
        self.assertTrue(any(item.startswith("B") for item in selected))


class ValidatorAndPatternsTests(unittest.TestCase):
    def test_validate_batch_and_duplicates(self) -> None:
        payload = {
            "questions": [
                {
                    "type": "MCQ",
                    "difficulty": "Easy",
                    "question": "What does CPU stand for?",
                    "options": {
                        "A": "Central Processing Unit",
                        "B": "Computer Personal Unit",
                        "C": "Core Processing Utility",
                        "D": "Central Program Unit",
                    },
                    "answer": "A",
                },
                {
                    "type": "Short answer",
                    "difficulty": "Medium",
                    "question": "Explain virtual memory briefly.",
                    "options": None,
                    "answer": "Virtual memory uses disk space to extend apparent RAM.",
                },
            ]
        }
        validated = validate_batch(payload, {"MCQ": 1, "Short answer": 1}, "Mixed", set())
        self.assertEqual(len(validated), 2)
        keys = question_keys(validated)
        with self.assertRaises(ValidationError):
            validate_batch({"questions": [payload["questions"][0]]}, {"MCQ": 1}, "Mixed", keys)

    def test_patterns_within_max_questions(self) -> None:
        for label, pattern in PAPER_PATTERNS.items():
            self.assertEqual(pattern.label, label)
            self.assertLessEqual(len(pattern.slots), 15)
            self.assertEqual(sum(pattern.type_counts.values()), len(pattern.slots))


class QuestionGeneratorAndPdfBuilderTests(unittest.TestCase):
    def test_generate_questions_strips_think_tags_and_builds_pdfs(self) -> None:
        fake_response = (
            "<think>Internal reasoning</think>\n"
            + json.dumps(
                {
                    "questions": [
                        {
                            "type": "MCQ",
                            "difficulty": "Easy",
                            "question": "Which gate outputs 1 only when both inputs are 1?",
                            "options": {"A": "OR", "B": "AND", "C": "XOR", "D": "NAND"},
                            "answer": "B",
                        },
                        {
                            "type": "Short answer",
                            "difficulty": "Medium",
                            "question": "Define Karnaugh map & explain why x < y matters.",
                            "options": None,
                            "answer": "A K-map is a visual grid for simplifying Boolean expressions.",
                        },
                    ]
                }
            )
        )
        with patch("services.question_generator._call_llm", return_value=fake_response):
            questions = generate_questions(
                ["Boolean algebra & logic gates excerpt."],
                {"MCQ": 1, "Short answer": 1},
                "Mixed",
                llm_override={"provider": "ollama"},
            )
        self.assertEqual(len(questions), 2)

        paper_pdf, key_pdf = build_pdfs(
            questions,
            "Digital Logic Practice",
            "Answer all questions.",
            include_student_fields=True,
        )
        self.assertTrue(paper_pdf.startswith(b"%PDF"))
        self.assertTrue(key_pdf.startswith(b"%PDF"))
        self.assertEqual(PDF_LAYOUT_VERSION, 1)

    def test_patterned_pdfs_midterm_and_endterm(self) -> None:
        for pattern in PAPER_PATTERNS.values():
            fake_questions = []
            for slot in pattern.slots:
                fake_questions.append(
                    {
                        "type": slot.type,
                        "difficulty": "Medium",
                        "question": f"Sample question for {slot.label} on computer architecture.",
                        "options": None,
                        "answer": f"Detailed model answer for {slot.label}.",
                        "course_outcomes": slot.default_co,
                    }
                )
            paper_pdf, key_pdf = build_pdfs(
                fake_questions,
                pattern.exam_title,
                "",
                include_student_fields=False,
                pattern=pattern,
                exam_header=ExamHeader(paper_code="ETCS-204", subject="Computer Organization", session="4th Sem"),
            )
            doc_paper = pymupdf.open(stream=io.BytesIO(paper_pdf), filetype="pdf")
            doc_key = pymupdf.open(stream=io.BytesIO(key_pdf), filetype="pdf")
            self.assertGreaterEqual(doc_paper.page_count, 1)
            self.assertGreaterEqual(doc_key.page_count, 1)
            doc_paper.close()
            doc_key.close()

    def test_resolve_llm_target_missing_key_raises(self) -> None:
        with self.assertRaises(GenerationError):
            resolve_llm_target({"provider": "gemini", "gemini_api_key": ""})


class StreamlitAppTests(unittest.TestCase):
    def test_app_renders_and_switches_patterns(self) -> None:
        app_path = str(Path(__file__).resolve().parent.parent / "app.py")
        at = AppTest.from_file(app_path, default_timeout=15)
        at.run()
        self.assertFalse(at.exception)
        self.assertEqual(at.title[0].value, "QnaGen")

        # Switch paper pattern to IPU Mid-Term and IPU End-Term
        pattern_box = next(sb for sb in at.selectbox if sb.label == "Paper pattern")
        pattern_box.select("IPU Mid-Term (30 Marks)").run()
        self.assertFalse(at.exception)
        pattern_box = next(sb for sb in at.selectbox if sb.label == "Paper pattern")
        pattern_box.select("IPU End-Term (75 Marks)").run()
        self.assertFalse(at.exception)


if __name__ == "__main__":
    unittest.main()
