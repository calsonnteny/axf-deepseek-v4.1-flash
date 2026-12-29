from io import BytesIO

import pytest
from pypdf import PdfReader, PdfWriter

from app.pdf import MAX_PDF_BYTES, PdfError, extract_pages


def make_pdf(page_texts: list[str]) -> bytes:
    """Bikin PDF minimal yang valid tanpa library tambahan."""
    def escape(text: str) -> bytes:
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").encode()

    n = len(page_texts)
    objects: list[bytes] = [b""] * (3 + 2 * n)
    objects[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    kids = b" ".join(f"{4 + 2 * i} 0 R".encode() for i in range(n))
    objects[1] = b"<< /Type /Pages /Kids [" + kids + b"] /Count " + str(n).encode() + b" >>"
    objects[2] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
    for i, text in enumerate(page_texts):
        content = b"BT /F1 12 Tf 72 720 Td (" + escape(text) + b") Tj ET" if text else b""
        page_id = 4 + 2 * i
        objects[page_id - 1] = (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792]"
            b" /Resources << /Font << /F1 3 0 R >> >> /Contents "
            + str(page_id + 1).encode()
            + b" 0 R >>"
        )
        objects[page_id] = (
            b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n"
            + content + b"\nendstream"
        )

    out = bytearray(b"%PDF-1.4\n")
    offsets = [len(out)]
    for i, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets[1:]:
        out += f"{off:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref}\n%%EOF\n"
    ).encode()
    return bytes(out)


def test_nomor_halaman_benar():
    pdf = make_pdf(["Halaman satu", "Page two", "Halaman tiga"])
    pages = extract_pages(pdf)
    assert len(pages) == 3
    assert "Halaman satu" in pages[0]
    assert "Page two" in pages[1]
    assert "Halaman tiga" in pages[2]


def test_halaman_kosong_di_tengah_tetap_ada():
    pdf = make_pdf(["Isi awal", "", "Isi akhir"])
    pages = extract_pages(pdf)
    assert len(pages) == 3
    assert pages[1] == ""
    assert "Isi akhir" in pages[2]


def test_file_kosong():
    with pytest.raises(PdfError, match="kosong"):
        extract_pages(b"")


def test_bukan_pdf():
    with pytest.raises(PdfError, match="bukan PDF"):
        extract_pages(b"halo ini teks biasa")


def test_pdf_rusak():
    with pytest.raises(PdfError, match="rusak"):
        extract_pages(b"%PDF-1.4\nini bukan isi pdf yang benar")


def test_melebihi_batas_ukuran():
    with pytest.raises(PdfError, match="10 MB"):
        extract_pages(b"%PDF-1.4\n" + b"0" * MAX_PDF_BYTES)


def test_pdf_tanpa_teks():
    with pytest.raises(PdfError, match="tidak berisi teks"):
        extract_pages(make_pdf([""]))


def test_pdf_terkunci_password():
    reader = PdfReader(BytesIO(make_pdf(["rahasia" ])))
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    writer.encrypt("sandi")
    buf = BytesIO()
    writer.write(buf)
    with pytest.raises(PdfError, match="terkunci"):
        extract_pages(buf.getvalue())
