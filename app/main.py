"""API FastAPI dan halaman web Tanya Materi."""
import os
import re
import secrets
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.chunks import chunk_pages
from app.embed import count_tokens, embed_texts
from app.llm import LLMError, answer_question
from app.pdf import MAX_PDF_BYTES, PdfError, extract_pages
from app.store import connect, count_chunks, get_document, replace_chunks, search

BASE_DIR = Path(__file__).resolve().parent
SESSION_COOKIE = "session_id"
_SESSION_RE = re.compile(r"^[A-Za-z0-9_-]{32,64}$")


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)


def create_app(db_path: str | Path | None = None) -> FastAPI:
    if db_path is None:
        db_path = Path(os.getenv("DB_PATH", "data/app.db"))
    db_path = Path(db_path)
    if str(db_path) != ":memory:":
        db_path.parent.mkdir(parents=True, exist_ok=True)

    app = FastAPI(title="Tanya Materi")

    @app.middleware("http")
    async def session_middleware(request: Request, call_next):
        sid = request.cookies.get(SESSION_COOKIE)
        is_new = not (sid and _SESSION_RE.match(sid))
        if is_new:
            sid = secrets.token_urlsafe(32)
        request.state.session_id = sid
        response = await call_next(request)
        if is_new:
            response.set_cookie(
                SESSION_COOKIE,
                sid,
                httponly=True,
                samesite="lax",
                max_age=7 * 24 * 3600,
            )
        return response

    def db():
        return connect(db_path)

    @app.get("/")
    def index():
        return FileResponse(BASE_DIR / "templates" / "index.html")

    app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

    @app.get("/api/material")
    def material(request: Request):
        conn = db()
        try:
            return {"document": get_document(conn, request.state.session_id)}
        finally:
            conn.close()

    @app.post("/api/upload")
    def upload(request: Request, file: UploadFile = File(...)):
        session_id = request.state.session_id
        filename = Path(file.filename or "").name.strip()
        if not filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail="File harus berformat PDF (.pdf).")
        data = file.file.read(MAX_PDF_BYTES + 1)
        if len(data) > MAX_PDF_BYTES:
            raise HTTPException(status_code=413, detail="Ukuran file melebihi 10 MB.")
        try:
            pages = extract_pages(data)
        except PdfError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None

        chunks = chunk_pages(pages, count_tokens=count_tokens)
        if not chunks:
            raise HTTPException(
                status_code=400, detail="PDF tidak berisi materi yang bisa dibaca."
            )
        vectors = embed_texts([c.text for c in chunks])
        conn = db()
        try:
            replace_chunks(conn, session_id, filename[:255], chunks, vectors)
        finally:
            conn.close()
        return {"doc_name": filename[:255], "pages": len(pages), "chunks": len(chunks)}

    @app.post("/api/ask")
    def ask(request: Request, body: AskRequest):
        session_id = request.state.session_id
        question = body.question.strip()
        if not question:
            raise HTTPException(status_code=400, detail="Pertanyaan tidak boleh kosong.")

        conn = db()
        try:
            if count_chunks(conn, session_id) == 0:
                raise HTTPException(
                    status_code=400, detail="Belum ada materi yang diunggah."
                )
            results = search(conn, session_id, embed_texts([question])[0])
        finally:
            conn.close()

        try:
            answer = answer_question(question, results)
        except LLMError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from None
        except RuntimeError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from None
        return {"answer": answer.text, "sources": answer.sources}

    return app


app = create_app()
