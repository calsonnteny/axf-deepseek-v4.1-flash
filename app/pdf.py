"""Ekstrak teks per halaman dari file PDF."""
from io import BytesIO

from pypdf import PdfReader

MAX_PDF_BYTES = 10 * 1024 * 1024


class PdfError(ValueError):
    """Error PDF dengan pesan yang aman ditampilkan ke pengguna."""


def extract_pages(data: bytes) -> list[str]:
    """Kembalikan teks tiap halaman; index 0 = halaman 1."""
    if not data or not data.strip():
        raise PdfError("File kosong.")
    if len(data) > MAX_PDF_BYTES:
        raise PdfError("Ukuran file melebihi 10 MB.")
    if data.lstrip()[:5] != b"%PDF-":
        raise PdfError("File bukan PDF.")

    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted and reader.decrypt("") == 0:
            raise PdfError("PDF terkunci dengan password.")
        pages = [page.extract_text() or "" for page in reader.pages]
    except PdfError:
        raise
    except Exception:
        # pypdf bisa melempar error apa saja untuk file rusak; anggap tidak terbaca.
        raise PdfError("PDF rusak atau tidak bisa dibaca.") from None

    if not pages:
        raise PdfError("PDF tidak punya halaman.")

    pages = [text.strip() for text in pages]
    if not any(pages):
        raise PdfError(
            "PDF tidak berisi teks yang bisa dibaca (kemungkinan hasil scan)."
        )
    return pages
