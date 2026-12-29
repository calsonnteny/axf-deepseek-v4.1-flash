import numpy as np
import pytest

from app.chunks import Chunk
from app.store import connect, save_chunks, search


def test_simpan_dan_cari_chunk_menyimpan_halaman():
    conn = connect(":memory:")
    chunks = [
        Chunk(page=1, text="Definisi jaringan syaraf tiruan."),
        Chunk(page=2, text="Algoritma backpropagation dan gradien."),
        Chunk(page=5, text="Evaluasi akurasi model klasifikasi."),
    ]
    vectors = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1]], dtype=np.float32)
    assert save_chunks(conn, "sesi-a", "materi.pdf", chunks, vectors) == 3

    results = search(conn, "sesi-a", np.array([0, 0.1, 0.9], dtype=np.float32), top_k=2)
    assert len(results) == 2
    assert results[0].page == 5
    assert results[0].score == pytest.approx(0.9)
    assert results[1].page == 2
    assert results[0].doc_name == "materi.pdf"


def test_hasil_tidak_tercampur_antar_sesi():
    conn = connect(":memory:")
    save_chunks(conn, "sesi-a", "a.pdf", [Chunk(page=1, text="punya A")], np.array([[1, 0]], np.float32))
    save_chunks(conn, "sesi-b", "b.pdf", [Chunk(page=1, text="punya B")], np.array([[1, 0]], np.float32))

    results = search(conn, "sesi-a", np.array([1, 0], np.float32))
    assert [r.text for r in results] == ["punya A"]
    assert search(conn, "sesi-c", np.array([1, 0], np.float32)) == []


def test_jumlah_chunk_dan_vector_harus_sama():
    conn = connect(":memory:")
    with pytest.raises(ValueError, match="harus sama"):
        save_chunks(conn, "sesi-a", "a.pdf", [Chunk(page=1, text="satu")], np.zeros((2, 2), np.float32))


def test_data_tersimpan_setelah_koneksi_baru(tmp_path):
    db = tmp_path / "data.db"
    conn = connect(db)
    save_chunks(conn, "sesi-a", "a.pdf", [Chunk(page=3, text="halaman tiga")], np.array([[0, 1]], np.float32))
    conn.close()

    conn2 = connect(db)
    results = search(conn2, "sesi-a", np.array([0, 1], np.float32))
    assert results[0].page == 3
    assert results[0].text == "halaman tiga"
