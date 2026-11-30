"""Text normalization, chunking, and cross-document excerpt sampling."""

import re


def clean_text(extracted: str) -> str:
    """Normalize extracted PDF text while preserving paragraph breaks."""
    if not extracted:
        return ""

    text = extracted.replace("\r\n", "\n").replace("\r", "\n")
    # Remove non-printable control characters except newline and tab.
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    joined = "\n".join(lines)
    joined = re.sub(r"\n{3,}", "\n\n", joined)
    return joined.strip()


def _find_split_index(text: str, start: int, limit: int) -> int:
    """Pick a clean split offset within [start + 1, start + limit]."""
    end = min(len(text), start + limit)
    if end == len(text):
        return end

    min_break = start + max(1, limit // 2)
    for separator in ("\n\n", "\n", ". ", " "):
        idx = text.rfind(separator, min_break, end)
        if idx != -1:
            return idx + len(separator)
    return end


def chunk_text(cleaned: str, chunk_chars: int) -> list[str]:
    """Split cleaned text into bounded chunks along natural boundaries."""
    if not cleaned:
        return []
    if chunk_chars < 1:
        raise ValueError("chunk_chars must be positive.")

    chunks: list[str] = []
    start = 0
    length = len(cleaned)
    while start < length:
        end = _find_split_index(cleaned, start, chunk_chars)
        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)
        start = end
    return chunks


def _sample_indices(total: int, count: int) -> list[int]:
    """Return ``count`` evenly spaced indices in ``range(total)``."""
    if count >= total:
        return list(range(total))
    if count == 1:
        return [0]
    return [round(i * (total - 1) / (count - 1)) for i in range(count)]


def select_study_chunks(
    doc_chunks_list: list[list[str]],
    max_chunks: int,
    chunk_chars: int,  # Kept for signature compatibility with app.py
) -> tuple[list[str], bool]:
    """Select up to ``max_chunks`` representative chunks across uploaded PDFs.

    Returns:
        ``(selected_chunks, sampled)`` where ``sampled`` is True when chunks
        had to be downsampled to fit within ``max_chunks``.
    """
    del chunk_chars
    non_empty = [chunks for chunks in doc_chunks_list if chunks]
    if not non_empty or max_chunks < 1:
        return [], False

    total_chunks = sum(len(chunks) for chunks in non_empty)
    if total_chunks <= max_chunks:
        return [chunk for chunks in non_empty for chunk in chunks], False

    doc_count = len(non_empty)
    quotas = [0] * doc_count
    if max_chunks >= doc_count:
        # Guarantee at least one chunk per document, then distribute proportionally.
        quotas = [1] * doc_count
        remaining = max_chunks - doc_count
    else:
        remaining = max_chunks

    capacities = [len(chunks) - quota for chunks, quota in zip(non_empty, quotas)]
    while remaining > 0 and any(cap > 0 for cap in capacities):
        for idx in range(doc_count):
            if remaining == 0:
                break
            if capacities[idx] > 0:
                quotas[idx] += 1
                capacities[idx] -= 1
                remaining -= 1

    selected: list[str] = []
    for chunks, quota in zip(non_empty, quotas):
        if quota <= 0:
            continue
        for chunk_idx in _sample_indices(len(chunks), quota):
            selected.append(chunks[chunk_idx])

    return selected[:max_chunks], True
