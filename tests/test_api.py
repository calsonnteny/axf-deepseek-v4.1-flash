import re

import numpy as np
import pytest
from fastapi.testclient import TestClient

import app.main as main
from app.llm import LLMError, Answer
from app.pdf import MAX_PDF_BYTES
from tests.test_pdf import make_pdf

KEYWORDS = ["alpha", "beta", "gamma", "tujuan", "proyek", "halaman"]


def fake_embed(texts: list[str]) -> np.ndarray:
    rows = []
    for text in texts:
        low = text.lower()
        vec = np.array([low.count(k) for k in KEYWORDS] + [1.0], dtype=np.float32)
        vec /= np.linalg.norm(vec)
        rows.append(vec)
    if not rows:
        return np.zeros((0, len(KEYWORDS) + 1), dtype=np.float32)
    return np.stack(rows)


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "embed_texts", fake_embed)
    monkeypatch.setattr(main, "count_tokens", lambda text: len(text.split()))
    return main.create_app(tmp_path / "test.db")


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client


def upload(client, pages, name="materi.pdf"):
    return client.post(
        "/api/upload",
        files={"file": (name, make_pdf(pages), "application/pdf")},
    )


def test_halaman_awal_dan_session_acak(app, client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Tanya Materi" in response.text
    assert 'name="viewport"' in response.text

    sid = client.cookies.get("session_id")
    assert re.fullmatch(r"[A-Za-z0-9_-]{43}", sid)
    set_cookie = response.headers.get("set-cookie", "")
    assert "HttpOnly" in set_cookie
    assert "samesite=lax" in set_cookie.lower()

    with TestClient(app) as other:
        other.get("/")
        other_sid = other.cookies.get("session_id")
        assert other_sid and other_sid != sid


def test_cookie_session_tidak_valid_diganti_baru(app):
    with TestClient(app) as client:
        response = client.get("/", headers={"cookie": "session_id=pendek"})
        set_cookie = response.headers.get("set-cookie", "")
        assert "pendek" not in set_cookie
        sid = client.cookies.get("session_id")
        assert re.fullmatch(r"[A-Za-z0-9_-]{43}", sid)


def test_upload_pdf_valid_kembalikan_info(client):
    response = upload(client, ["alpha tujuan proyek", "alpha halaman dua"])
    assert response.status_code == 200
    data = response.json()
    assert data["doc_name"] == "materi.pdf"
    assert data["pages"] == 2
    assert data["chunks"] == 2
    assert client.cookies.get("session_id")


def test_upload_tolak_ekstensi_bukan_pdf(client):
    response = client.post(
        "/api/upload",
        files={"file": ("materi.txt", b"halo", "text/plain")},
    )
    assert response.status_code == 400
    assert "PDF" in response.json()["detail"]


def test_upload_tolak_file_bukan_pdf_dan_rusak(client):
    bukan_pdf = client.post(
        "/api/upload", files={"file": ("materi.pdf", b"bukan pdf", "application/pdf")}
    )
    assert bukan_pdf.status_code == 400
    assert "bukan PDF" in bukan_pdf.json()["detail"]

    rusak = client.post(
        "/api/upload",
        files={"file": ("materi.pdf", b"%PDF-1.4\nrusak", "application/pdf")},
    )
    assert rusak.status_code == 400
    assert "rusak" in rusak.json()["detail"]


def test_upload_tolak_file_kosong(client):
    response = client.post(
        "/api/upload", files={"file": ("kosong.pdf", b"", "application/pdf")}
    )
    assert response.status_code == 400
    assert "kosong" in response.json()["detail"].lower()


def test_upload_tolak_file_lebih_dari_10_mb(client):
    response = client.post(
        "/api/upload",
        files={
            "file": (
                "besar.pdf",
                b"%PDF-1.4\n" + b"0" * MAX_PDF_BYTES,
                "application/pdf",
            )
        },
    )
    assert response.status_code == 413
    assert "10 MB" in response.json()["detail"]


def test_ask_tanpa_materi_memberi_pesan_jelas(client):
    response = client.post("/api/ask", json={"question": "apa itu alpha?"})
    assert response.status_code == 400
    assert "Belum ada materi" in response.json()["detail"]


def test_ask_pertanyaan_kosong_ditolak(client):
    upload(client, ["alpha tujuan proyek"])
    response = client.post("/api/ask", json={"question": "   "})
    assert response.status_code == 400
    assert "kosong" in response.json()["detail"].lower()


def test_ask_memanggil_llm_dengan_chunk_sesi_sendiri(client, monkeypatch):
    upload(client, ["alpha tujuan proyek", "alpha halaman dua"])
    calls = []

    def fake_answer(question, results):
        calls.append((question, results))
        return Answer("Jawaban alpha [hal 1]", [1])

    monkeypatch.setattr(main, "answer_question", fake_answer)
    response = client.post("/api/ask", json={"question": "apa itu alpha?"})
    assert response.status_code == 200
    assert response.json() == {"answer": "Jawaban alpha [hal 1]", "sources": [1]}
    assert calls[0][0] == "apa itu alpha?"
    assert calls[0][1]
    assert all("alpha" in result.text for result in calls[0][1])


def test_data_antar_pengguna_tidak_tercampur(app, monkeypatch):
    calls = []

    def fake_answer(question, results):
        calls.append([result.text for result in results])
        return Answer("ok [hal 1]", [1])

    monkeypatch.setattr(main, "answer_question", fake_answer)

    with TestClient(app) as client_a, TestClient(app) as client_b:
        assert upload(client_a, ["alpha tujuan proyek"]).status_code == 200
        assert upload(client_b, ["beta materi kedua"]).status_code == 200

        assert client_a.post("/api/ask", json={"question": "alpha"}).status_code == 200
        assert client_b.post("/api/ask", json={"question": "beta"}).status_code == 200

        assert calls[0] and all("alpha" in text for text in calls[0])
        assert calls[1] and all("beta" in text for text in calls[1])

        # B bertanya soal alpha tetap tidak melihat materi A.
        assert client_b.post("/api/ask", json={"question": "alpha"}).status_code == 200
        assert all("beta" in text for text in calls[2])
        assert not any("alpha" in text for text in calls[2])

        # Upload ulang di A hanya mengganti materi A, tidak menyentuh B.
        assert upload(client_a, ["beta pengganti di A"]).status_code == 200
        assert client_a.post("/api/ask", json={"question": "beta"}).status_code == 200
        assert calls[3] == ["beta pengganti di A"] or all(
            "beta pengganti" in text for text in calls[3]
        )
        assert client_b.post("/api/ask", json={"question": "beta"}).status_code == 200
        assert all("beta materi kedua" in text for text in calls[4])

    with TestClient(app) as client_c:
        response = client_c.post("/api/ask", json={"question": "beta"})
        assert response.status_code == 400


def test_llm_error_dikembalikan_dengan_pesan_jelas(client, monkeypatch):
    upload(client, ["alpha tujuan proyek"])

    def raise_llm_error(question, results):
        raise LLMError(
            "LLM menolak karena batas permintaan atau kuota habis (HTTP 429). "
            "Coba lagi beberapa saat lagi."
        )

    monkeypatch.setattr(main, "answer_question", raise_llm_error)
    response = client.post("/api/ask", json={"question": "apa itu alpha?"})
    assert response.status_code == 503
    detail = response.json()["detail"]
    assert "429" in detail
    assert "Coba lagi" in detail


def test_konfigurasi_llm_hilang_jadi_pesan_jelas(client, monkeypatch):
    upload(client, ["alpha tujuan proyek"])

    def raise_config_error(question, results):
        raise RuntimeError("Konfigurasi LLM belum lengkap di .env: LLM_API_KEY")

    monkeypatch.setattr(main, "answer_question", raise_config_error)
    response = client.post("/api/ask", json={"question": "apa itu alpha?"})
    assert response.status_code == 500
    assert "LLM_API_KEY" in response.json()["detail"]


def test_materi_aktif_per_sesi_dan_upload_ulang(app):
    with TestClient(app) as client_a, TestClient(app) as client_b:
        assert client_a.get("/api/material").json() == {"document": None}

        upload(client_a, ["alpha tujuan proyek", "alpha halaman dua"])
        document = client_a.get("/api/material").json()["document"]
        assert document == {"doc_name": "materi.pdf", "pages": 2, "chunks": 2}
        assert client_b.get("/api/material").json() == {"document": None}

        upload(client_a, ["beta materi baru"], name="baru.pdf")
        assert client_a.get("/api/material").json()["document"] == {
            "doc_name": "baru.pdf",
            "pages": 1,
            "chunks": 1,
        }
        assert client_b.get("/api/material").json() == {"document": None}


def test_upload_gagal_tidak_menghapus_materi_aktif(client):
    upload(client, ["alpha tujuan proyek"])
    rusak = client.post(
        "/api/upload",
        files={"file": ("rusak.pdf", b"%PDF-1.4\nrusak", "application/pdf")},
    )
    assert rusak.status_code == 400
    document = client.get("/api/material").json()["document"]
    assert document["doc_name"] == "materi.pdf"


def test_file_statis_tersedia(client):
    html = client.get("/")
    assert html.status_code == 200
    assert 'id="active-material"' in html.text
    js = client.get("/static/app.js")
    assert js.status_code == 200
    assert "Mencari jawaban" in js.text
    assert "/api/material" in js.text
    assert "clearAnswer()" in js.text
    css = client.get("/static/style.css")
    assert css.status_code == 200
    assert "max-width" in css.text
