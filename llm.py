import os
import httpx
import asyncio
import logging

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from openai import AsyncOpenAI
from dotenv import load_dotenv

NO_ANSWER = "资料里没有相关内容"
LLM_MODEL = "deepseek-flash"

MAX_CONCURRENT_LLM_CALLS = 5
QUEUE_WAIT_SECONDS = 10
_llm_semaphore = asyncio.Semaphore(MAX_CONCURRENT_LLM_CALLS)


class LLMBusyError(Exception):
    """排队等名额超时，服务繁忙。"""


logger = logging.getLogger(__name__)

load_dotenv()
client = AsyncOpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
    timeout=httpx.Timeout(connect=5.0, read=30.0, write=30.0, pool=30.0),
    max_retries=0,
)
SYSTEM_PROMPT = {
    "role": "system",
    "content": "你是笔记问答机器人。请用纯文本回答。不要使用任何 Markdown 格式，包括加粗（两个星号）、标题、列表符号和代码块。",
}


@asynccontextmanager
async def _llm_slot():
    try:
        async with asyncio.timeout(QUEUE_WAIT_SECONDS):
            await _llm_semaphore.acquire()
    except TimeoutError:
        logger.warning("排队超时，服务繁忙")
        raise LLMBusyError("服务繁忙，请稍后重试")
    try:
        yield
    finally:
        _llm_semaphore.release()


def build_answer_prompt(question: str, chunks: list[str]) -> str:
    parts = []
    for i, chunk in enumerate(chunks, 1):
        parts.append(f"【资料{i}】\n{chunk}")
    context = "\n\n".join(parts)

    prompt = f"""请只根据下面的资料回答问题。
    如果资料里没有相关内容，请直接回答：{NO_ANSWER}。资料不等于你的自身信息，当问到你自己而资料没明说是关于你的，不要转述资料中的内容，直接回答{NO_ANSWER}。不要使用资料以外的知识。

    {context}

    问题：{question}"""
    return prompt


async def stream_chat(question: str) -> AsyncGenerator[str, None]:
    user_message = {"role": "user", "content": question}
    async with _llm_slot():
        stream = await client.chat.completions.create(
            model=LLM_MODEL,
            messages=[SYSTEM_PROMPT] + [user_message],
            stream=True,
        )
        completed = False
        try:
            async for chunk in stream:
                piece = chunk.choices[0].delta.content
                if piece:
                    yield piece
            completed = True
        finally:
            await stream.close()
            if completed:
                logger.info("stream_chat 正常结束，已关闭上游流")
            else:
                logger.info("stream_chat 被打断，已关闭上游流")


async def chat(question: str) -> str:
    user_message = {"role": "user", "content": question}
    async with _llm_slot():
        response = await client.chat.completions.create(
            model=LLM_MODEL,
            messages=[SYSTEM_PROMPT] + [user_message],
        )
        return response.choices[0].message.content


async def answer_stream(question: str, chunks: list[str]) -> AsyncGenerator[str, None]:
    prompt = build_answer_prompt(question, chunks)
    async for piece in stream_chat(prompt):
        yield piece


async def answer(question: str, chunks: list[str]) -> str:
    prompt = build_answer_prompt(question, chunks)
    return await chat(prompt)
