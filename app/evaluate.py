"""Logika Tahap 5: validasi file pertanyaan, penilaian jawaban, perkiraan biaya."""
import json
from dataclasses import dataclass
from pathlib import Path

from app.llm import NOT_FOUND


class QuestionFormatError(ValueError):
    """Isi file pertanyaan tidak sesuai format."""


@dataclass(frozen=True)
class QuestionSpec:
    question: str
    expected_pages: tuple[int, ...] = ()
    expected_keywords: tuple[str, ...] = ()
    expect_not_found: bool = False


def _parse_question(item: object) -> QuestionSpec:
    if not isinstance(item, dict):
        raise QuestionFormatError("Setiap pertanyaan harus berupa objek JSON.")
    question = item.get("question")
    if not isinstance(question, str) or not question.strip():
        raise QuestionFormatError("Field 'question' wajib berisi teks yang tidak kosong.")

    expect_not_found = item.get("expect_not_found", False)
    if not isinstance(expect_not_found, bool):
        raise QuestionFormatError(f"'{question}': 'expect_not_found' harus true/false.")

    pages = item.get("expected_pages", [])
    if not isinstance(pages, list) or any(
        not isinstance(p, int) or isinstance(p, bool) or p < 1 for p in pages
    ):
        raise QuestionFormatError(
            f"'{question}': 'expected_pages' harus daftar nomor halaman (bilangan bulat >= 1)."
        )

    keywords = item.get("expected_keywords", [])
    if not isinstance(keywords, list) or any(
        not isinstance(k, str) or not k.strip() for k in keywords
    ):
        raise QuestionFormatError(
            f"'{question}': 'expected_keywords' harus daftar teks yang tidak kosong."
        )

    if expect_not_found:
        if pages:
            raise QuestionFormatError(
                f"'{question}': 'expected_pages' harus kosong kalau 'expect_not_found' true."
            )
    else:
        if not pages:
            raise QuestionFormatError(
                f"'{question}': isi 'expected_pages' (minimal satu halaman), "
                "atau set 'expect_not_found': true."
            )
        if not keywords:
            raise QuestionFormatError(
                f"'{question}': isi 'expected_keywords' (minimal satu kata kunci) "
                "untuk menilai jawaban benar."
            )
    return QuestionSpec(
        question=question.strip(),
        expected_pages=tuple(pages),
        expected_keywords=tuple(k.strip() for k in keywords),
        expect_not_found=expect_not_found,
    )


def load_questions(path: str | Path) -> list[QuestionSpec]:
    path = Path(path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise QuestionFormatError(f"File pertanyaan tidak ditemukan: {path}") from None
    except json.JSONDecodeError as exc:
        raise QuestionFormatError(f"JSON tidak valid di {path}: {exc}") from None
    if not isinstance(raw, list) or not raw:
        raise QuestionFormatError(
            "Isi file harus berupa array JSON berisi minimal satu pertanyaan."
        )
    return [_parse_question(item) for item in raw]


def is_not_found(text: str) -> bool:
    return text.strip().lower().rstrip(".") == NOT_FOUND


def score_answer(spec: QuestionSpec, answer) -> tuple[bool, bool]:
    """(jawaban_benar, halaman_benar)."""
    sources = set(answer.sources)
    if spec.expect_not_found:
        return is_not_found(answer.text), not sources
    text = answer.text.lower()
    answer_ok = all(keyword.lower() in text for keyword in spec.expected_keywords)
    pages_ok = set(spec.expected_pages).issubset(sources)
    return answer_ok, pages_ok


def estimate_cost(
    input_tokens: int | None,
    output_tokens: int | None,
    price_input_per_1m: float,
    price_output_per_1m: float,
) -> float:
    """Perkiraan biaya (USD) dari jumlah token dan harga per 1 juta token."""
    return (
        (input_tokens or 0) * price_input_per_1m
        + (output_tokens or 0) * price_output_per_1m
    ) / 1_000_000
