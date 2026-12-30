"""Tanya jawab materi PDF pakai LLM.

Pakai: .venv/bin/python scripts/ask.py materi.pdf "pertanyaan kamu"
Butuh .env: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL (contoh di .env.example).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.chunks import chunk_pages
from app.embed import count_tokens, embed_texts
from app.llm import LLMError, answer_question
from app.pdf import extract_pages
from app.store import connect, save_chunks, search


def main() -> None:
    if len(sys.argv) != 3:
        print('Pakai: python scripts/ask.py materi.pdf "pertanyaan"')
        raise SystemExit(1)
    pdf_path, question = sys.argv[1], sys.argv[2]
    pages = extract_pages(Path(pdf_path).read_bytes())
    chunks = chunk_pages(pages, count_tokens=count_tokens)
    vectors = embed_texts([c.text for c in chunks])
    conn = connect(":memory:")
    save_chunks(conn, "demo", Path(pdf_path).name, chunks, vectors)
    results = search(conn, "demo", embed_texts([question])[0])
    try:
        answer = answer_question(question, results)
    except LLMError as exc:
        print(f"Gagal bertanya ke LLM: {exc}", file=sys.stderr)
        raise SystemExit(1)
    except RuntimeError as exc:
        # misalnya .env belum lengkap
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1)
    print(answer.text)
    if answer.sources:
        print("Sumber: halaman " + ", ".join(str(page) for page in answer.sources))


if __name__ == "__main__":
    main()
