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


def test_header_footer_berulang_dibuang():
    pages = [
        f"Modul Kuliah Algoritma | {i}\n"
        f"Isi unik halaman {i} tentang materi kuliah.\n"
        "Universitas Contoh"
        for i in range(1, 6)
    ]
    chunks = chunk_pages(pages)
    texts = "\n".join(c.text for c in chunks)
    assert "Modul Kuliah Algoritma" not in texts
    assert "Universitas Contoh" not in texts
    for i in range(1, 6):
        assert any(f"Isi unik halaman {i}" in c.text for c in chunks if c.page == i)


def test_nomor_halaman_berbeda_tiap_halaman_dibuang():
    pages = [f"Halaman {i} dari 5\nIsi unik {i}." for i in range(1, 6)]
    texts = "\n".join(c.text for c in chunk_pages(pages))
    assert "Halaman 1 dari 5" not in texts
    assert "Isi unik 1." in texts


def test_teks_berulang_di_tengah_halaman_tidak_dibuang():
    pages = [
        "Header Berulang\n"
        f"Baris pembuka unik {i}.\n"
        "Kalimat yang sengaja diulang di tengah.\n"
        f"Baris penutup unik {i}.\n"
        "Footer Berulang"
        for i in range(1, 5)
    ]
    texts = "\n".join(c.text for c in chunk_pages(pages))
    assert "Header Berulang" not in texts
    assert "Footer Berulang" not in texts
    assert texts.count("Kalimat yang sengaja diulang di tengah.") == 4


def test_halaman_daftar_isi_tidak_diindex_dan_nomor_halaman_tetap():
    toc = (
        "DAFTAR ISI\n"
        "BAB 1 PENDAHULUAN ........ 3\n"
        "1.1 Latar Belakang ........ 3\n"
        "1.2 Tujuan Proyek ........ 3\n"
        "BAB 2 TINJAUAN PUSTAKA ........ 5"
    )
    chunks = chunk_pages([toc, "Isi bab satu.", "Isi bab dua."])
    assert [(c.page, c.text) for c in chunks] == [
        (2, "Isi bab satu."),
        (3, "Isi bab dua."),
    ]


def test_baris_daftar_isi_di_halaman_biasa_dibuang():
    page = "Isi materi penting.\nDaftar isi palsu ........ 9\nPenutup materi."
    text = chunk_pages([page])[0].text
    assert "Isi materi penting." in text
    assert "Penutup materi." in text
    assert "Daftar isi palsu" not in text


def test_daftar_bernomor_tidak_terbelah_saat_chunking():
    items = [
        f"{i}. Poin tujuan nomor {i} menjelaskan manfaat proyek ini secara rinci untuk pengguna."
        for i in range(1, 8)
    ]
    chunks = chunk_pages(["Tujuan\n" + "\n".join(items)])
    assert len(chunks) > 1
    assert chunks[0].text.startswith("Tujuan\n1. Poin tujuan nomor 1")
    for chunk in chunks:
        for line in chunk.text.splitlines():
            assert line == "Tujuan" or line in items
    joined = "\n".join(c.text for c in chunks)
    assert all(item in joined for item in items)
