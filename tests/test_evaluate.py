import json
from pathlib import Path

import pytest

from app.evaluate import (
    QuestionFormatError,
    QuestionSpec,
    estimate_cost,
    load_questions,
    score_answer,
)
from app.llm import NOT_FOUND, Answer


def write_json(tmp_path: Path, data) -> Path:
    path = tmp_path / "questions.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_load_questions_format_valid(tmp_path):
    path = write_json(
        tmp_path,
        [
            {
                "question": "Apa tujuan proyek ini?",
                "expected_pages": [3],
                "expected_keywords": ["tujuan", "aplikasi"],
            },
            {"question": "Siapa presiden pertama?", "expect_not_found": True},
        ],
    )
    specs = load_questions(path)
    assert len(specs) == 2
    assert specs[0] == QuestionSpec(
        question="Apa tujuan proyek ini?",
        expected_pages=(3,),
        expected_keywords=("tujuan", "aplikasi"),
    )
    assert specs[1].expect_not_found is True
    assert specs[1].expected_pages == ()


def test_load_questions_menolak_format_salah(tmp_path):
    with pytest.raises(QuestionFormatError, match="minimal satu pertanyaan"):
        load_questions(write_json(tmp_path, []))

    with pytest.raises(QuestionFormatError, match="question"):
        load_questions(write_json(tmp_path, [{"expected_pages": [1]}]))

    with pytest.raises(QuestionFormatError, match="expected_keywords"):
        load_questions(
            write_json(
                tmp_path, [{"question": "Q?", "expected_pages": [1]}]
            )
        )

    with pytest.raises(QuestionFormatError, match="expected_pages"):
        load_questions(
            write_json(tmp_path, [{"question": "Q?", "expect_not_found": True, "expected_pages": [1]}])
        )

    path = tmp_path / "rusak.json"
    path.write_text("{bukan json", encoding="utf-8")
    with pytest.raises(QuestionFormatError, match="JSON tidak valid"):
        load_questions(path)


def test_file_contoh_valid():
    path = Path(__file__).resolve().parent.parent / "eval" / "questions.example.json"
    specs = load_questions(path)
    assert len(specs) >= 2


def test_score_jawaban_dalam_materi():
    spec = QuestionSpec(
        question="Apa tujuan proyek ini?",
        expected_pages=(3,),
        expected_keywords=("tujuan", "aplikasi"),
    )
    answer = Answer("Tujuan proyek adalah aplikasi tanya jawab [hal 3].", [3])
    assert score_answer(spec, answer) == (True, True)

    kurang_keyword = Answer("Tujuan proyek ini mulia [hal 3].", [3])
    assert score_answer(spec, kurang_keyword) == (False, True)

    salah_halaman = Answer("Tujuan proyek adalah aplikasi [hal 4].", [4])
    assert score_answer(spec, salah_halaman) == (True, False)


def test_score_jawaban_di_luar_materi():
    spec = QuestionSpec(question="Siapa presiden pertama?", expect_not_found=True)
    assert score_answer(spec, Answer(NOT_FOUND, [])) == (True, True)
    assert score_answer(spec, Answer("Presiden pertama adalah Soekarno [hal 1].", [1])) == (
        False,
        False,
    )
    assert score_answer(spec, Answer(NOT_FOUND, [3])) == (True, False)


def test_perkiraan_biaya():
    assert estimate_cost(1_000_000, 1_000_000, 1.5, 2.0) == pytest.approx(3.5)
    assert estimate_cost(500, 100, 2.0, 4.0) == pytest.approx(0.0014)
    assert estimate_cost(None, None, 1.0, 1.0) == 0
    assert estimate_cost(1000, 1000, 0, 0) == 0
