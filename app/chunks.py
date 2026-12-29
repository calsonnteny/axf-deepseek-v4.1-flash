"""Rapikan teks halaman lalu potong jadi chunk yang menyimpan nomor halaman."""
import re
from dataclasses import dataclass

# ~80-110 token per chunk; model embedding memotong teks di 128 token.
CHUNK_SIZE = 400
CHUNK_OVERLAP = 80

_SPACED_CAPS = re.compile(r"\b[A-Z](?: [A-Z]){2,}\b")
_LIST_MARKER = re.compile(r"^(?:[-*•]|\(?\d+[.)]|\(?[A-Za-z][.)])\s")
_SENTENCE_END = (".", "!", "?", ":", ";")


@dataclass(frozen=True)
class Chunk:
    page: int  # nomor halaman PDF, mulai 1
    text: str


def normalize_text(text: str) -> str:
    """Gabung baris yang terpotong di tengah kalimat; daftar bernomor tetap per baris."""
    text = _SPACED_CAPS.sub(lambda m: m.group(0).replace(" ", ""), text)
    lines: list[str] = []
    for raw in text.splitlines():
        line = re.sub(r"[ \t]+", " ", raw).strip()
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


def split_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    text = text.strip()
    if not text:
        return []
    if size <= overlap:
        raise ValueError("size harus lebih besar dari overlap")

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            cut = text.rfind(" ", start + size // 2, end)
            if cut != -1:
                end = cut
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        nxt = max(end - overlap, start + 1)
        space = text.find(" ", nxt, end)
        start = space + 1 if space != -1 else nxt
    return chunks


def chunk_pages(
    pages: list[str], size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP
) -> list[Chunk]:
    """Satu halaman dirapikan lalu dipotong; chunk tidak pernah menyeberang halaman."""
    chunks: list[Chunk] = []
    for page_number, raw in enumerate(pages, start=1):
        for piece in split_text(normalize_text(raw), size, overlap):
            chunks.append(Chunk(page=page_number, text=piece))
    return chunks
