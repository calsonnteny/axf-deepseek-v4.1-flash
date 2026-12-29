from app.chunks import CHUNK_SIZE, chunk_pages, normalize_text, split_text


def test_setiap_chunk_menyimpan_nomor_halaman():
    chunks = chunk_pages(["Isi halaman satu.", "Isi halaman dua.", "Isi halaman tiga."])
    assert [(c.page, c.text) for c in chunks] == [
        (1, "Isi halaman satu."),
        (2, "Isi halaman dua."),
        (3, "Isi halaman tiga."),
    ]


def test_chunk_tidak_menyeberang_halaman():
    page1 = " ".join(f"satu{i}" for i in range(120))
    page2 = " ".join(f"dua{i}" for i in range(120))
    chunks = chunk_pages([page1, page2])
    assert any(c.page == 1 for c in chunks) and any(c.page == 2 for c in chunks)
    assert all("satu" in c.text for c in chunks if c.page == 1)
    assert all("dua" not in c.text for c in chunks if c.page == 1)
    assert all(c.page == 2 for c in chunks if "dua" in c.text)
    assert all(len(c.text) <= CHUNK_SIZE for c in chunks)


def test_baris_terpotong_di_tengah_kalimat_digabung():
    raw = "Penelitian ini bertujuan untuk\nmenganalisis pengaruh suhu terhadap\nlaju reaksi."
    assert normalize_text(raw) == "Penelitian ini bertujuan untuk menganalisis pengaruh suhu terhadap laju reaksi."


def test_kalimat_baru_tidak_digabung():
    raw = "Kalimat pertama selesai.\nKalimat kedua dimulai."
    assert normalize_text(raw) == "Kalimat pertama selesai.\nKalimat kedua dimulai."


def test_daftar_bernomor_tidak_rusak():
    raw = (
        "Langkah berikut wajib diikuti:\n"
        "1. Pertama lakukan ini\n"
        "2. Kedua lakukan itu\n"
        "yang panjang sekali.\n"
        "3. Ketiga selesai"
    )
    assert normalize_text(raw) == (
        "Langkah berikut wajib diikuti:\n"
        "1. Pertama lakukan ini\n"
        "2. Kedua lakukan itu yang panjang sekali.\n"
        "3. Ketiga selesai"
    )


def test_daftar_bullet_tidak_rusak():
    raw = "Poin penting:\n- satu\n- dua\nlanjutan dua.\n- tiga"
    assert normalize_text(raw) == "Poin penting:\n- satu\n- dua lanjutan dua.\n- tiga"


def test_judul_huruf_berjarak_dirapikan():
    assert normalize_text("L A P O R A N\nPraktikum") == "LAPORAN\nPraktikum"


def test_split_text_ada_overlap_dan_ukuran_terbatas():
    text = " ".join(f"kata{i}" for i in range(120))
    chunks = split_text(text)
    assert len(chunks) > 1
    assert all(len(c) <= CHUNK_SIZE for c in chunks)
    for i in range(120):
        assert f"kata{i}" in " ".join(chunks)
    tail_word = chunks[0].split()[-1]
    assert tail_word in chunks[1].split()[:20]


def test_halaman_kosong_tidak_menghasilkan_chunk():
    assert chunk_pages(["", "   \n  "]) == []
