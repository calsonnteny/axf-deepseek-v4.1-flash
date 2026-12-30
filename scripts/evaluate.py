"""Jalankan daftar pertanyaan evaluasi terhadap satu PDF.

Pakai: .venv/bin/python scripts/evaluate.py materi.pdf [eval/questions.json]
Harga token opsional di .env (USD per 1 juta token):
LLM_PRICE_INPUT_PER_1M dan LLM_PRICE_OUTPUT_PER_1M.
"""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.chunks import chunk_pages
from app.config import get_llm_config
from app.embed import count_tokens, embed_texts
from app.evaluate import (
    QuestionFormatError,
    estimate_cost,
    load_questions,
    score_answer,
)
from app.llm import NOT_FOUND, LLMError, Answer, answer_question
from app.pdf import PdfError, extract_pages
from app.store import connect, replace_chunks, search

DEFAULT_QUESTIONS = Path(__file__).resolve().parent.parent / "eval" / "questions.json"


def _price(name: str) -> float:
    raw = os.getenv(name, "0").strip() or "0"
    try:
        value = float(raw)
    except ValueError:
        raise ValueError(
            f"{name} harus angka (USD per 1 juta token), sekarang: {raw!r}"
        ) from None
    if value < 0:
        raise ValueError(f"{name} tidak boleh negatif.")
    return value


def _mark(ok: bool) -> str:
    return "BENAR" if ok else "SALAH"


def main() -> None:
    if len(sys.argv) not in (2, 3):
        print("Pakai: python scripts/evaluate.py materi.pdf [eval/questions.json]")
        raise SystemExit(1)
    pdf_path = Path(sys.argv[1])
    questions_path = Path(sys.argv[2]) if len(sys.argv) == 3 else DEFAULT_QUESTIONS
    try:
        specs = load_questions(questions_path)
        pages = extract_pages(pdf_path.read_bytes())
        price_in = _price("LLM_PRICE_INPUT_PER_1M")
        price_out = _price("LLM_PRICE_OUTPUT_PER_1M")
        get_llm_config()
    except (QuestionFormatError, PdfError, OSError, RuntimeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1)

    chunks = chunk_pages(pages, count_tokens=count_tokens)
    vectors = embed_texts([c.text for c in chunks])
    conn = connect(":memory:")
    replace_chunks(conn, "eval", pdf_path.name, chunks, vectors)
    print(f"Materi: {pdf_path.name} ({len(pages)} halaman, {len(chunks)} chunk)")
    print(f"Pertanyaan: {len(specs)} dari {questions_path}\n")

    total_time = total_in = total_out = 0
    total_cost = 0.0
    answer_correct = pages_correct = 0

    for i, spec in enumerate(specs, 1):
        started = time.perf_counter()
        error = None
        try:
            results = search(conn, "eval", embed_texts([spec.question])[0])
            answer = answer_question(spec.question, results)
        except (LLMError, RuntimeError) as exc:
            error = str(exc)
            answer = Answer(NOT_FOUND, [])
        elapsed = time.perf_counter() - started

        if error is None:
            answer_ok, pages_ok = score_answer(spec, answer)
        else:
            answer_ok = pages_ok = False

        tokens_in = answer.input_tokens or 0
        tokens_out = answer.output_tokens or 0
        cost = estimate_cost(
            answer.input_tokens, answer.output_tokens, price_in, price_out
        )
        answer_correct += int(answer_ok)
        pages_correct += int(pages_ok)
        total_time += elapsed
        total_in += tokens_in
        total_out += tokens_out
        total_cost += cost

        print(
            f"{i}. [jawaban {_mark(answer_ok)} | halaman {_mark(pages_ok)}] "
            f"{elapsed:.2f}s | token {tokens_in}/{tokens_out} | ${cost:.6f}"
        )
        print(f"   T: {spec.question}")
        if error is not None:
            print(f"   Error: {error}")
        else:
            print(f"   J: {answer.text}")
            print(f"   Sumber: {answer.sources} | diharapkan: {list(spec.expected_pages)}")

    n = len(specs)
    print("\nRingkasan:")
    print(f"- Jawaban benar : {answer_correct}/{n}")
    print(f"- Halaman benar : {pages_correct}/{n}")
    print(f"- Waktu total   : {total_time:.2f}s (rata-rata {total_time / n:.2f}s)")
    print(f"- Token         : masuk {total_in}, keluar {total_out}")
    print(f"- Perkiraan biaya: ${total_cost:.6f}")
    if price_in == 0 and price_out == 0:
        print(
            "  (harga token belum diisi; isi LLM_PRICE_INPUT_PER_1M dan "
            "LLM_PRICE_OUTPUT_PER_1M di .env)"
        )


if __name__ == "__main__":
    main()
