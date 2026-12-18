import asyncio

import rag


async def fake_retrieve(question, index, emb, k=6):
    return ["假资料"], [{"chunk": "假资料", "cosine": 0.99}]


def test_ask_uses_fake_answer(monkeypatch):
    calls = []

    async def fake_answer(question, chunks):
        calls.append((question, chunks))
        return "这是假回答"

    monkeypatch.setattr(rag, "retrieve", fake_retrieve)
    monkeypatch.setattr(rag, "answer", fake_answer)

    reply, results = asyncio.run(rag.ask("随便问点什么", index=None, emb=None))

    assert reply == "这是假回答"
    assert results[0]["chunk"] == "假资料"
    assert calls == [("随便问点什么", ["假资料"])]