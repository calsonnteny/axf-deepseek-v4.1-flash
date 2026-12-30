"""Coba chunking + pencarian tanpa LLM.

Pakai: .venv/bin/python scripts/search.py materi.pdf "pertanyaan kamu"
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.chunks import chunk_pages
from app.embed import count_tokens, embed_texts
from app.pdf import extract_pages
from app.store import connect, save_chunks, search


def main() -> None:
    if len(sys.argv) != 3:
        print('Pakai: python scripts/search.py materi.pdf "pertanyaan"')
        raise SystemExit(1)
    pdf_path, question = sys.argv[1], sys.argv[2]
    pages = extract_pages(Path(pdf_path).read_bytes())
    chunks = chunk_pages(pages, count_tokens=count_tokens)
    vectors = embed_texts([c.text for c in chunks])
    conn = connect(":memory:")
    save_chunks(conn, "demo", Path(pdf_path).name, chunks, vectors)
    results = search(conn, "demo", embed_texts([question])[0])
    print(f"{len(pages)} halaman, {len(chunks)} chunk")
    for r in results:
        preview = r.text.replace("\n", " ")[:160]
        print(f"\n[{r.doc_name} hal {r.page}] skor={r.score:.3f}\n{preview}")


if __name__ == "__main__":
    main()
