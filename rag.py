from vector_store import search
from llm import answer, answer_stream, NO_ANSWER

TOP_K = 6

async def retrieve(question: str, index, emb, k: int = TOP_K):
    query_vec = await emb.get_embedding(question, index["model"])
    results = search(query_vec, index, k=k)
    chunks = [item["chunk"] for item in results]

    return chunks, results

async def ask(question: str, index, emb, k: int = TOP_K):
    chunks, results = await retrieve(question, index, emb, k=k)
    reply = await answer(question, chunks)

    return reply, results

async def ask_stream(question: str, index, emb, k: int = TOP_K):
    chunks, results = await retrieve(question, index, emb, k=k)

    parts = []
    async for piece in answer_stream(question, chunks):
        parts.append(piece)
        yield {"type": "chunk", "content": piece}

    reply = "".join(parts)
    refused = NO_ANSWER in reply

    if not refused:
        yield {"type": "sources", "sources": [{"chunk": item["chunk"], "cosine": round(item["cosine"], 3)} for item in results]}

    yield {"type": "done", "refused": refused}