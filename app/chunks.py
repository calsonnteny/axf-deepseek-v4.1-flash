"""Rapikan teks halaman lalu potong jadi chunk yang menyimpan nomor halaman."""
import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Callable

# ~80-110 token per chunk; model embedding memotong teks di 128 token.
CHUNK_SIZE = 400
CHUNK_OVERLAP = 80
MAX_TOKENS = 120

_SPACED_CAPS = re.compile(r"\b[A-Z](?: [A-Z]){2,}\b")
_LIST_MARKER = re.compile(r"^(?:[-*•]|\(?\d+[.)]|\(?[A-Za-z][.)])\s")
_SENTENCE_END = (".", "!", "?", ":", ";")
_PAGE_NUMBER = re.compile(
    r"^(?:[-–—]?\s*\d{1,4}\s*[-–—]?|"
    r"halaman\s+\d+(?:\s*(?:dari|/)\s*\d+)?|"
    r"page\s+\d+(?:\s+of\s+\d+)?|\d{1,4}\s*/\s*\d{1,4})$",
    re.IGNORECASE,
)
_TRAILING_PAGE_NO = re.compile(r"\s*[-–—|]?\s*\d{1,4}\s*$")
_TOC_LINE = re.compile(r"\.{3,}|(?:\.\s){3,}|…")
_TOC_TITLE = re.compile(r"^(?:daftar isi|table of contents|contents)$", re.IGNORECASE)
_TOC_ENTRY = re.compile(
    r"^(?:BAB\s+[IVXLC\d]+|\d+\.\d+(?:\.\d+)*\.?|[A-Z]\.)\s+\S.*\s+(?:\d{1,4}|[ivxlcdm]{1,6})$",
    re.IGNORECASE,
)
_EDGE_LINES = 2


@dataclass(frozen=True)
class Chunk:
    page: int  # nomor halaman PDF, mulai 1
    text: str


def _tidy(line: str) -> str:
    return re.sub(r"[ \t]+", " ", line).strip()


def _edge_indices(lines: list[str], k: int = _EDGE_LINES) -> set[int]:
    nonempty = [i for i, line in enumerate(lines) if line.strip()]
    return set(nonempty[:k]) | set(nonempty[-k:])


def _edge_key(text: str) -> str:
    """Kunci baris header/footer tanpa nomor halaman di ujungnya."""
    return _TRAILING_PAGE_NO.sub("", text).strip()


def remove_headers_footers(pages: list[str]) -> list[str]:
    """Buang baris yang berulang di zona atas/bawah banyak halaman, plus nomor halaman."""
    split = [page.splitlines() for page in pages]
    edge_counts: Counter[str] = Counter()
    for lines in split:
        keys = {_edge_key(_tidy(lines[i])) for i in _edge_indices(lines)}
        edge_counts.update(key for key in keys if key)

    threshold = max(3, math.ceil(len(pages) * 0.4))
    repeated = {key for key, count in edge_counts.items() if count >= threshold}

    cleaned: list[str] = []
    for lines in split:
        edge = _edge_indices(lines)
        kept = []
        for i, line in enumerate(lines):
            if i in edge:
                text = _tidy(line)
                if text in repeated or _edge_key(text) in repeated or _PAGE_NUMBER.match(text):
                    continue
            kept.append(line)
        cleaned.append("\n".join(kept))
    return cleaned


def _is_toc_page(lines: list[str]) -> bool:
    nonempty = [_tidy(line) for line in lines if line.strip()]
    if any(_TOC_TITLE.match(line) for line in nonempty[:3]):
        return True
    dotted = sum(1 for line in lines if _TOC_LINE.search(line))
    entries = sum(1 for line in nonempty if _TOC_ENTRY.match(line))
    return dotted >= 3 or (entries >= 4 and entries >= len(nonempty) * 0.6)


def drop_toc(text: str) -> str:
    """Buang halaman daftar isi; di halaman biasa, buang baris bertitik pemandu."""
    lines = text.splitlines()
    if _is_toc_page(lines):
        return ""
    return "\n".join(line for line in lines if not _TOC_LINE.search(line))


def clean_pages(pages: list[str]) -> list[str]:
    """Bersihkan header/footer dan daftar isi; jumlah & urutan halaman tetap."""
    return [drop_toc(page) for page in remove_headers_footers(pages)]


def normalize_text(text: str) -> str:
    """Gabung baris yang terpotong di tengah kalimat; daftar bernomor tetap per baris."""
    text = _SPACED_CAPS.sub(lambda m: m.group(0).replace(" ", ""), text)
    lines: list[str] = []
    for raw in text.splitlines():
        line = _tidy(raw)
        if not line:
            continue
        if lines and _continues(lines[-1], line):
            lines[-1] += " " + line
        else:
            lines.append(line)
    return "\n".join(lines)


def _continues(prev: str, line: str) -> bool:
    if prev.endswith(_SENTENCE_END):
        return False
    if _LIST_MARKER.match(line):
        return False
    return line[0].islower() or line[0] in ",)]"


def _find_cut(text: str, start: int, end: int) -> int:
    """Titik potong <= end: utamakan batas baris, lalu batas kata, lalu potong paksa."""
    if end - start <= 1:
        return end
    low = start + (end - start) // 2
    newline = text.rfind("\n", low, end)
    if newline != -1:
        return newline
    space = text.rfind(" ", low, end)
    if space != -1:
        return space
    return end


def split_text(
    text: str,
    size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
    count_tokens: Callable[[str], int] | None = None,
    max_tokens: int = MAX_TOKENS,
) -> list[str]:
    text = text.strip()
    if not text:
        return []
    if size <= overlap:
        raise ValueError("size harus lebih besar dari overlap")

    chunks: list[str] = []
    start = 0
    n = len(text)
    while start < n:
        boundary = min(start + size, n)
        if count_tokens is not None:
            # Batas karakter terbesar yang masih muat di max_tokens.
            lo, hi = start + 1, boundary
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if count_tokens(text[start:mid]) <= max_tokens:
                    lo = mid
                else:
                    hi = mid - 1
            boundary = lo
        end = _find_cut(text, start, boundary) if boundary < n else boundary
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= n:
            break
        if text[end] == "\n":
            # Potong di batas baris: item daftar tidak terbelah, lanjut item berikutnya utuh.
            start = end + 1
            while start < n and text[start] == "\n":
                start += 1
        else:
            nxt = max(end - overlap, start + 1)
            space = text.find(" ", nxt, end)
            start = space + 1 if space != -1 else nxt
    return chunks


def chunk_pages(
    pages: list[str],
    size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
    count_tokens: Callable[[str], int] | None = None,
    max_tokens: int = MAX_TOKENS,
) -> list[Chunk]:
    """Halaman dibersihkan lalu dipotong; chunk tidak pernah menyeberang halaman."""
    chunks: list[Chunk] = []
    for page_number, raw in enumerate(clean_pages(pages), start=1):
        for piece in split_text(normalize_text(raw), size, overlap, count_tokens, max_tokens):
            chunks.append(Chunk(page=page_number, text=piece))
    return chunks
