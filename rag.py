from vector_store import search
from llm import answer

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