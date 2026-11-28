from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from llm import answer, AnswerError
from pydantic import BaseModel
from store import list_sources, get_chunks, search

import time

app = FastAPI()

app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
def home():
    return FileResponse("static/index.html")


@app.get("/api/files")
def files():
    return {"files": list_sources()}


@app.get("/api/files/{name}/chunks")
def file_chunks(name: str):
    chunks = get_chunks(name)
    if not chunks:
        raise HTTPException(status_code=404, detail="No such document")
    return {"file": name, "chunks": chunks}


# Schema
class AskRequest(BaseModel):
    question: str

@app.post("/api/ask")
def ask(req: AskRequest):
    question = req.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question is empty")

    t0 = time.perf_counter()
    hits = search(question)
    t1 = time.perf_counter()
    try:
        reply = answer(question, hits)
    except AnswerError as e:
        raise HTTPException(status_code=502, detail=str(e))
    t2 = time.perf_counter()

    return {
        "answer": reply,
        "sources": [
            {"n": i, "source": h["source"], "chunk": h["chunk"],
             "distance": round(h["distance"], 3)}
            for i, h in enumerate(hits, 1)
        ],
        "search_Time(ms)": round((t1 - t0) * 1000),
        "answer_Time(ms)": round((t2 - t1) * 1000),
        "cached": False,
    }