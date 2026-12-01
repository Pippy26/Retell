import os

from rag import ask
from llm import NO_ANSWER
from openai import AsyncOpenAI
from fastapi import FastAPI, Request
from dotenv import load_dotenv
from build_index import INDEX_PATH
from vector_store import load_index
from pydantic import BaseModel, Field
from contextlib import asynccontextmanager
from embeddings import SiliconFlowEmbedding

load_dotenv()
client = AsyncOpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com",
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("开始加载索引...")
    app.state.index = load_index(INDEX_PATH)
    app.state.emb = SiliconFlowEmbedding()
    print("索引加载完成，服务就绪")

    yield

# 把lifespan绑定给FastAPI应用
app = FastAPI(lifespan=lifespan)

class Question(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)

class SourceItem(BaseModel):
    chunk: str
    cosine: float

class AskResponse(BaseModel):
    answer: str
    sources: list[SourceItem]


@app.post("/ask", response_model=AskResponse)
async def handle_ask(q: Question, request: Request):
    index = request.app.state.index
    emb = request.app.state.emb
    reply, results = await ask(q.question, index, emb)
    for item in results:
        item["cosine"] = float(item["cosine"])
    if NO_ANSWER not in reply:
        return {"answer": reply, "sources": results}
    return {"answer": reply, "sources": []}


@app.get("/health")
async def health():
    return {"status": "ok"}
