import json
import logging

from llm import NO_ANSWER
from llm import LLMBusyError
from build_index import INDEX_PATH
from vector_store import load_index
from rag import ask, ask_stream, retrieve
from contextlib import asynccontextmanager
from embeddings import SiliconFlowEmbedding
from pydantic_core import PydanticCustomError
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, Request, HTTPException
from pydantic import BaseModel, Field, field_validator
from openai import APIError, AuthenticationError, RateLimitError, APIConnectionError

logging.basicConfig(level=logging.INFO)

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("开始加载索引...")
    app.state.index = load_index(INDEX_PATH)
    app.state.emb = SiliconFlowEmbedding()
    print("索引加载完成，服务就绪")

    yield

# 把lifespan绑定给FastAPI应用
app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["POST", "GET"],
    allow_headers=["Content-Type"]
)

MAX_QUESTION_LENGTH = 500
class Question(BaseModel):
    question: str = Field(..., min_length=1, max_length=MAX_QUESTION_LENGTH)

    @field_validator("question")
    @classmethod
    def not_blank(cls, v: str):
        if v.strip() == "":
            raise PydanticCustomError(
                "blank_string",
                "question不能仅为空白字符"
            )
        return v.strip()

class SourceItem(BaseModel):
    chunk: str
    cosine: float

class AskResponse(BaseModel):
    answer: str
    sources: list[SourceItem]

def _raise_for_upstream_error(e: Exception):
    if isinstance(e, AuthenticationError):
        logging.exception("大模型密钥认证失败")
        raise HTTPException(status_code=502, detail="API密钥错误，请检查配置")
    if isinstance(e, RateLimitError):
        logging.exception("服务器大模型接口限流/配额耗尽")
        raise HTTPException(status_code=503, detail="服务暂时繁忙，请稍后重试")
    if isinstance(e, APIConnectionError):
        logging.exception("无法连接到大模型上游服务")
        raise HTTPException(status_code=502, detail="连接大模型服务失败")
    if isinstance(e, APIError):
        logging.exception("大模型服务返回异常")
        raise HTTPException(status_code=502, detail="大模型服务调用异常")
    if isinstance(e, LLMBusyError):
        raise HTTPException(status_code=503, detail="服务繁忙，请稍后重试")
    raise e

@app.post("/ask", response_model=AskResponse)
async def handle_ask(q: Question, request: Request):
    index = request.app.state.index
    emb = request.app.state.emb
    try:
        reply, results = await ask(q.question, index, emb)
    except (AuthenticationError, RateLimitError, APIConnectionError, APIError, LLMBusyError) as e:
        _raise_for_upstream_error(e)

    for item in results:
        item["cosine"] = float(round(item["cosine"], 3))
    if NO_ANSWER not in reply:
        return {"answer": reply, "sources": results}
    return {"answer": reply, "sources": []}

@app.post("/ask/stream")
async def handle_ask_stream(q: Question, request: Request):
    index = request.app.state.index
    emb = request.app.state.emb

    try:
        chunks, results = await retrieve(q.question, index, emb)
    except (AuthenticationError, RateLimitError, APIConnectionError, APIError) as e:
        _raise_for_upstream_error(e)

    async def event_stream():
        try:
            async for event in ask_stream(q.question, chunks, results):
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        except LLMBusyError:
            error_event = {"type": "error", "message": "服务繁忙，请稍后重试", "code": "busy"}
            yield f"data: {json.dumps(error_event, ensure_ascii=False)}\n\n"
        except Exception:
            logging.exception("流式生成出错")
            error_event = {"type": "error", "message": "生成出错，请稍后重试", "code": "upstream_error"}
            yield f"data: {json.dumps(error_event, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")

@app.get("/health")
async def health():
    return {"status": "ok"}
