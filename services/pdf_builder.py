"""ReportLab PDF generation for QnaGen question papers and answer keys."""

from dataclasses import dataclass
from io import BytesIO
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

PDF_LAYOUT_VERSION = 1


@dataclass(frozen=True)
class ExamHeader:
    """Optional exam header metadata printed at the top of patterned papers."""

    paper_code: str = ""
    subject: str = ""
    session: str = ""


def _esc(text: Any) -> str:
    """Escape XML-reserved characters and convert newlines to <br/> tags."""
    raw = str(text or "").strip()
    return escape(raw).replace("\n", "<br/>")


def _header_value(value: str, blank_len: int = 22) -> str:
    cleaned = value.strip()
    return _esc(cleaned) if cleaned else "_" * blank_len


def _build_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "QnTitle",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=15,
            leading=19,
            alignment=TA_CENTER,
            spaceAfter=4,
            textColor=colors.HexColor("#111827"),
        ),
        "subtitle": ParagraphStyle(
            "QnSubtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=10,
            leading=14,
            alignment=TA_CENTER,
            spaceAfter=6,
            textColor=colors.HexColor("#374151"),
        ),
        "meta_left": ParagraphStyle(
            "QnMetaLeft",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13,
            alignment=TA_LEFT,
            textColor=colors.HexColor("#111827"),
        ),
        "meta_right": ParagraphStyle(
            "QnMetaRight",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13,
            alignment=TA_RIGHT,
            textColor=colors.HexColor("#111827"),
        ),
        "section": ParagraphStyle(
            "QnSection",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=15,
            spaceBefore=10,
            spaceAfter=5,
            textColor=colors.HexColor("#1F2937"),
        ),
        "instructions": ParagraphStyle(
            "QnInstructions",
            parent=base["Normal"],
            fontName="Helvetica-Oblique",
            fontSize=9.5,
            leading=13,
            spaceBefore=2,
            spaceAfter=8,
            textColor=colors.HexColor("#374151"),
        ),
        "question": ParagraphStyle(
            "QnQuestion",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#111827"),
        ),
        "question_bold": ParagraphStyle(
            "QnQuestionBold",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#111827"),
        ),
        "option": ParagraphStyle(
            "QnOption",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13,
            leftIndent=10,
            textColor=colors.HexColor("#1F2937"),
        ),
        "answer": ParagraphStyle(
            "QnAnswer",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13.5,
            leftIndent=8,
            textColor=colors.HexColor("#065F46"),
        ),
        "table_head": ParagraphStyle(
            "QnTableHead",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=12,
            alignment=TA_LEFT,
            textColor=colors.HexColor("#111827"),
        ),
        "table_center": ParagraphStyle(
            "QnTableCenter",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#111827"),
        ),
        "or_divider": ParagraphStyle(
            "QnOrDivider",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=12,
            alignment=TA_CENTER,
            spaceBefore=3,
            spaceAfter=3,
            textColor=colors.HexColor("#4B5563"),
        ),
    }


def _new_doc(buffer: BytesIO, title: str) -> tuple[SimpleDocTemplate, float]:
    margin = 16 * mm
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=title,
    )
    content_width = A4[0] - 2 * margin
    return doc, content_width


def _append_exam_header(
    story: list[Any],
    styles: dict[str, ParagraphStyle],
    content_width: float,
    paper_title: str,
    pattern: Any,
    exam_header: ExamHeader | None,
    instructions: str,
) -> None:
    header = exam_header or ExamHeader()
    top_table = Table(
        [
            [
                Paragraph(f"<b>Paper Code:</b> {_header_value(header.paper_code, 16)}", styles["meta_left"]),
                Paragraph(f"<b>Time:</b> {_esc(pattern.duration)}", styles["meta_right"]),
            ],
            [
                Paragraph(f"<b>Session:</b> {_header_value(header.session, 20)}", styles["meta_left"]),
                Paragraph(f"<b>Max. Marks:</b> {pattern.total_marks}", styles["meta_right"]),
            ],
        ],
        colWidths=[content_width * 0.62, content_width * 0.38],
    )
    top_table.setStyle(
        TableStyle(
            [
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    story.append(top_table)
    story.append(Spacer(1, 6))
    story.append(Paragraph(_esc(paper_title), styles["title"]))
    story.append(
        Paragraph(f"<b>Subject:</b> {_header_value(header.subject, 36)}", styles["subtitle"])
    )
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#9CA3AF")))
    story.append(Spacer(1, 6))

    default_inst = getattr(pattern, "default_instructions", "").strip()
    extra_inst = instructions.strip()
    if default_inst and extra_inst:
        effective_instructions = f"{default_inst}\n{extra_inst}"
    else:
        effective_instructions = extra_inst or default_inst
    if effective_instructions:
        story.append(
            Paragraph(f"<b>Instructions:</b> {_esc(effective_instructions)}", styles["instructions"])
        )


def _format_question_html(question: dict[str, Any]) -> str:
    parts = [_esc(question["question"])]
    if question["type"] == "MCQ" and isinstance(question.get("options"), dict):
        for letter in "ABCD":
            opt = question["options"].get(letter, "")
            parts.append(f"<br/><b>({letter})</b> {_esc(opt)}")
    return "".join(parts)


def _build_standard_paper(
    questions: list[dict[str, Any]],
    paper_title: str,
    instructions: str,
    include_student_fields: bool,
    styles: dict[str, ParagraphStyle],
) -> bytes:
    buf = BytesIO()
    doc, content_width = _new_doc(buf, paper_title)
    story: list[Any] = [Paragraph(_esc(paper_title), styles["title"])]

    if include_student_fields:
        fields_table = Table(
            [
                [
                    Paragraph("<b>Name:</b> _______________________________", styles["meta_left"]),
                    Paragraph("<b>Date:</b> __________________", styles["meta_right"]),
                ]
            ],
            colWidths=[content_width * 0.65, content_width * 0.35],
        )
        fields_table.setStyle(
            TableStyle(
                [
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(fields_table)

    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#9CA3AF")))
    story.append(Spacer(1, 6))

    if instructions.strip():
        story.append(Paragraph(f"<b>Instructions:</b> {_esc(instructions)}", styles["instructions"]))

    for idx, q in enumerate(questions, start=1):
        block: list[Any] = [
            Paragraph(
                f"<b>{idx}.</b> {_esc(q['question'])} "
                f"<font size='8.5' color='#6B7280'>[{_esc(q['type'])} · {_esc(q['difficulty'])}]</font>",
                styles["question"],
            )
        ]
        if q["type"] == "MCQ" and isinstance(q.get("options"), dict):
            opt_rows = [
                [
                    Paragraph(f"<b>(A)</b> {_esc(q['options']['A'])}", styles["option"]),
                    Paragraph(f"<b>(B)</b> {_esc(q['options']['B'])}", styles["option"]),
                ],
                [
                    Paragraph(f"<b>(C)</b> {_esc(q['options']['C'])}", styles["option"]),
                    Paragraph(f"<b>(D)</b> {_esc(q['options']['D'])}", styles["option"]),
                ],
            ]
            opt_table = Table(opt_rows, colWidths=[content_width * 0.5, content_width * 0.5])
            opt_table.setStyle(
                TableStyle(
                    [
                        ("LEFTPADDING", (0, 0), (-1, -1), 6),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                        ("TOPPADDING", (0, 0), (-1, -1), 2),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ]
                )
            )
            block.append(opt_table)
        elif q["type"] == "Short answer":
            block.append(Spacer(1, 14))
        else:
            block.append(Spacer(1, 24))
        block.append(Spacer(1, 6))
        story.append(KeepTogether(block))

    doc.build(story)
    return buf.getvalue()


def _build_table_paper(
    questions: list[dict[str, Any]],
    paper_title: str,
    instructions: str,
    pattern: Any,
    exam_header: ExamHeader | None,
    styles: dict[str, ParagraphStyle],
) -> bytes:
    buf = BytesIO()
    doc, content_width = _new_doc(buf, paper_title)
    story: list[Any] = []
    _append_exam_header(story, styles, content_width, paper_title, pattern, exam_header, instructions)

    col_widths = [
        content_width * 0.11,
        content_width * 0.67,
        content_width * 0.10,
        content_width * 0.12,
    ]
    rows: list[list[Any]] = [
        [
            Paragraph("Q. No.", styles["table_head"]),
            Paragraph("Question", styles["table_head"]),
            Paragraph("Marks", styles["table_head"]),
            Paragraph("CO(s)", styles["table_head"]),
        ]
    ]
    style_cmds: list[tuple[Any, ...]] = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F3F4F6")),
        ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#D1D5DB")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]

    last_section = None
    for slot, q in zip(pattern.slots, questions):
        if slot.section and slot.section != last_section:
            row_idx = len(rows)
            rows.append([Paragraph(f"<b>{_esc(slot.section)}</b>", styles["question_bold"]), "", "", ""])
            style_cmds.extend(
                [
                    ("SPAN", (0, row_idx), (-1, row_idx)),
                    ("BACKGROUND", (0, row_idx), (-1, row_idx), colors.HexColor("#F9FAFB")),
                ]
            )
            last_section = slot.section

        co_text = q.get("course_outcomes") or slot.default_co or "—"
        rows.append(
            [
                Paragraph(f"<b>{_esc(slot.label)}</b>", styles["question"]),
                Paragraph(_format_question_html(q), styles["question"]),
                Paragraph(str(slot.marks), styles["table_center"]),
                Paragraph(_esc(co_text), styles["table_center"]),
            ]
        )

    exam_table = Table(rows, colWidths=col_widths, repeatRows=1)
    exam_table.setStyle(TableStyle(style_cmds))
    story.append(exam_table)
    doc.build(story)
    return buf.getvalue()


def _build_sectioned_paper(
    questions: list[dict[str, Any]],
    paper_title: str,
    instructions: str,
    pattern: Any,
    exam_header: ExamHeader | None,
    styles: dict[str, ParagraphStyle],
) -> bytes:
    buf = BytesIO()
    doc, content_width = _new_doc(buf, paper_title)
    story: list[Any] = []
    _append_exam_header(story, styles, content_width, paper_title, pattern, exam_header, instructions)

    last_section = None
    for slot, q in zip(pattern.slots, questions):
        if slot.section and slot.section != last_section:
            story.append(Paragraph(_esc(slot.section), styles["section"]))
            last_section = slot.section

        row = Table(
            [
                [
                    Paragraph(f"<b>{_esc(slot.label)}</b>", styles["question_bold"]),
                    Paragraph(_format_question_html(q), styles["question"]),
                    Paragraph(f"<b>[{slot.marks}]</b>", styles["meta_right"]),
                ]
            ],
            colWidths=[content_width * 0.11, content_width * 0.79, content_width * 0.10],
        )
        row.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 2),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.append(KeepTogether([row]))
        if slot.note == "OR":
            story.append(Paragraph("— OR —", styles["or_divider"]))
        else:
            story.append(Spacer(1, 4))

    doc.build(story)
    return buf.getvalue()


def _build_answer_key(
    questions: list[dict[str, Any]],
    paper_title: str,
    pattern: Any,
    exam_header: ExamHeader | None,
    styles: dict[str, ParagraphStyle],
) -> bytes:
    buf = BytesIO()
    doc, _ = _new_doc(buf, f"{paper_title} — Answer Key")
    story: list[Any] = [Paragraph(f"{_esc(paper_title)} — Answer Key", styles["title"])]

    if exam_header and (exam_header.paper_code or exam_header.subject or exam_header.session):
        parts = []
        if exam_header.paper_code:
            parts.append(f"<b>Paper Code:</b> {_esc(exam_header.paper_code)}")
        if exam_header.subject:
            parts.append(f"<b>Subject:</b> {_esc(exam_header.subject)}")
        if exam_header.session:
            parts.append(f"<b>Session:</b> {_esc(exam_header.session)}")
        story.append(Paragraph(" &nbsp;|&nbsp; ".join(parts), styles["subtitle"]))

    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#9CA3AF")))
    story.append(Spacer(1, 8))

    slots = pattern.slots if pattern else ()
    for idx, q in enumerate(questions):
        slot = slots[idx] if idx < len(slots) else None
        label = slot.label if slot else f"Q{idx + 1}"
        meta_bits = [q["type"], q["difficulty"]]
        if slot:
            meta_bits.append(f"{slot.marks} Marks")
        if pattern and pattern.table_layout:
            co = q.get("course_outcomes") or (slot.default_co if slot else "")
            if co:
                meta_bits.append(co)

        if q["type"] == "MCQ" and isinstance(q.get("options"), dict):
            ans_letter = q["answer"]
            ans_text = q["options"].get(ans_letter, "")
            answer_html = f"<b>Answer: ({_esc(ans_letter)})</b> {_esc(ans_text)}"
        else:
            answer_html = f"<b>Model Answer:</b> {_esc(q['answer'])}"

        block = [
            Paragraph(
                f"<b>{_esc(label)}.</b> {_esc(q['question'])} "
                f"<font size='8.5' color='#6B7280'>[{' · '.join(_esc(b) for b in meta_bits)}]</font>",
                styles["question"],
            ),
            Spacer(1, 3),
            Paragraph(answer_html, styles["answer"]),
            Spacer(1, 8),
        ]
        story.append(KeepTogether(block))

    doc.build(story)
    return buf.getvalue()


def build_pdfs(
    questions: list[dict[str, Any]],
    paper_title: str,
    instructions: str,
    include_student_fields: bool,
    *,
    pattern: Any = None,
    exam_header: ExamHeader | None = None,
) -> tuple[bytes, bytes]:
    """Generate both the Question Paper PDF and Answer Key PDF as byte payloads."""
    styles = _build_styles()
    if pattern is None:
        paper_bytes = _build_standard_paper(
            questions, paper_title, instructions, include_student_fields, styles
        )
    elif pattern.table_layout:
        paper_bytes = _build_table_paper(
            questions, paper_title, instructions, pattern, exam_header, styles
        )
    else:
        paper_bytes = _build_sectioned_paper(
            questions, paper_title, instructions, pattern, exam_header, styles
        )

    key_bytes = _build_answer_key(questions, paper_title, pattern, exam_header, styles)
    return paper_bytes, key_bytes
