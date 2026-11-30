"""Fixed university exam paper patterns and slot definitions."""

from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True)
class QuestionSlot:
    """Single question slot within a fixed paper pattern."""

    label: str
    type: str
    marks: int
    section: str = ""
    note: str = ""
    default_co: str = ""


@dataclass(frozen=True)
class PaperPattern:
    """Structured exam paper template with fixed question slots."""

    label: str
    exam_title: str
    table_layout: bool
    duration: str
    total_marks: int
    slots: tuple[QuestionSlot, ...]
    default_instructions: str = ""

    @property
    def type_counts(self) -> dict[str, int]:
        """Return count of questions grouped by question type."""
        counts = Counter(slot.type for slot in self.slots)
        return dict(counts)


_MIDTERM_SLOTS = (
    QuestionSlot("Q1(a)", "Short answer", 2, section="Question 1 (Compulsory)", default_co="CO1"),
    QuestionSlot("Q1(b)", "Short answer", 2, section="Question 1 (Compulsory)", default_co="CO1"),
    QuestionSlot("Q1(c)", "Short answer", 2, section="Question 1 (Compulsory)", default_co="CO2"),
    QuestionSlot("Q1(d)", "Short answer", 2, section="Question 1 (Compulsory)", default_co="CO2"),
    QuestionSlot("Q1(e)", "Short answer", 2, section="Question 1 (Compulsory)", default_co="CO1"),
    QuestionSlot("Q2(a)", "Long answer", 5, section="Unit I", default_co="CO1"),
    QuestionSlot("Q2(b)", "Long answer", 5, section="Unit I", default_co="CO2"),
    QuestionSlot("Q3(a)", "Long answer", 5, section="Unit II", default_co="CO2"),
    QuestionSlot("Q3(b)", "Long answer", 5, section="Unit II", default_co="CO3"),
)

_ENDTERM_SLOTS = (
    QuestionSlot("Q1(a)", "Short answer", 3, section="Question 1 (Compulsory)"),
    QuestionSlot("Q1(b)", "Short answer", 3, section="Question 1 (Compulsory)"),
    QuestionSlot("Q1(c)", "Short answer", 3, section="Question 1 (Compulsory)"),
    QuestionSlot("Q1(d)", "Short answer", 3, section="Question 1 (Compulsory)"),
    QuestionSlot("Q1(e)", "Short answer", 3, section="Question 1 (Compulsory)"),
    QuestionSlot("Q2", "Long answer", 15, section="Unit I — Attempt any one", note="OR"),
    QuestionSlot("Q3", "Long answer", 15, section="Unit I — Attempt any one"),
    QuestionSlot("Q4", "Long answer", 15, section="Unit II — Attempt any one", note="OR"),
    QuestionSlot("Q5", "Long answer", 15, section="Unit II — Attempt any one"),
    QuestionSlot("Q6", "Long answer", 15, section="Unit III — Attempt any one", note="OR"),
    QuestionSlot("Q7", "Long answer", 15, section="Unit III — Attempt any one"),
    QuestionSlot("Q8", "Long answer", 15, section="Unit IV — Attempt any one", note="OR"),
    QuestionSlot("Q9", "Long answer", 15, section="Unit IV — Attempt any one"),
)

PAPER_PATTERNS: dict[str, PaperPattern] = {
    "IPU Mid-Term (30 Marks)": PaperPattern(
        label="IPU Mid-Term (30 Marks)",
        exam_title="MID-TERM EXAMINATION",
        table_layout=True,
        duration="1½ Hours",
        total_marks=30,
        slots=_MIDTERM_SLOTS,
        default_instructions="Question 1 is compulsory. Attempt all questions from Unit I and Unit II.",
    ),
    "IPU End-Term (75 Marks)": PaperPattern(
        label="IPU End-Term (75 Marks)",
        exam_title="END-TERM EXAMINATION",
        table_layout=False,
        duration="3 Hours",
        total_marks=75,
        slots=_ENDTERM_SLOTS,
        default_instructions="Question 1 is compulsory. Attempt one question from each unit (Units I–IV).",
    ),
}
