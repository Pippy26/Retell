from vector_store import search
from llm import answer

TOP_K = 6

async def ask(question: str, index, emb, k: int = TOP_K):
    query_vec = await emb.get_embedding(question, index["model"])
    results = search(query_vec, index, k=k)
    chunks = [item["chunk"] for item in results]
    reply = await answer(question, chunks)

    return reply, results