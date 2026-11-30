"""PDF text extraction and size/page limit validation using PyMuPDF."""

import pymupdf


class PDFInputError(Exception):
    """Raised when an uploaded PDF cannot be read or violates input limits."""


class PDFPageLimitError(PDFInputError):
    """Raised when adding a PDF would exceed the combined page budget."""


def extract_pdf_text(data: bytes, max_file_mb: int, remaining_pages: int) -> tuple[str, int]:
    """Extract selectable text and page count from raw PDF bytes.

    Args:
        data: Raw PDF file bytes.
        max_file_mb: Maximum allowed single-file size in megabytes.
        remaining_pages: Remaining combined page budget across uploads.

    Returns:
        A tuple of ``(extracted_text, page_count)``.

    Raises:
        PDFPageLimitError: If the document exceeds ``remaining_pages``.
        PDFInputError: If the file is empty, oversized, encrypted, or invalid.
    """
    if not data:
        raise PDFInputError("The uploaded file is empty.")

    max_bytes = max_file_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise PDFInputError(f"The file exceeds the {max_file_mb} MB limit.")

    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise PDFInputError("Could not open this file as a valid PDF.") from exc

    try:
        if doc.needs_pass or doc.is_encrypted:
            raise PDFInputError("Password-protected PDFs are not supported.")

        page_count = doc.page_count
        if page_count <= 0:
            raise PDFInputError("The PDF contains no pages.")
        if page_count > remaining_pages:
            raise PDFPageLimitError(
                f"PDF has {page_count} pages, exceeding the remaining {remaining_pages}-page budget."
            )

        pages = [page.get_text("text") or "" for page in doc]
    finally:
        doc.close()

    return "\n\n".join(pages), page_count
