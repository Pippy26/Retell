from fastapi.testclient import TestClient
from llm import LLMBusyError
import rag
import pytest

from api import app

client = TestClient(app)


@pytest.mark.parametrize(
    "body",
    [
        {"question": ""},
        {},
        {"question": 123},
        {"question": "问" * 501},
        {"question": " "},
    ],
)
def test_ask_invalid(body):
    response = client.post("/ask", json=body)
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert any("question" in err["loc"] for err in detail)

def test_health():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def fake_retrieve(question, index, emb, k=6):
    return ["假资料"], [{"chunk": "假资料", "cosine": 0.99}]


async def fake_answer(question, chunks):
    return "这是假回答"


@pytest.fixture
def fake_ask(monkeypatch):
    monkeypatch.setattr(app.state, "index", None, raising=False)
    monkeypatch.setattr(app.state, "emb", None, raising=False)
    monkeypatch.setattr(rag, "retrieve", fake_retrieve)
    monkeypatch.setattr(rag, "answer", fake_answer)

def test_ask(fake_ask):
    response = client.post("/ask", json={"question": "随便问点什么"})
    assert response.status_code == 200
    assert response.json() == {
        "answer": "这是假回答",
        "sources": [{"chunk": "假资料", "cosine": 0.99}],
    }

def test_ask_length_boundary(fake_ask):
    ok = client.post("/ask", json={"question": "问" * 500})
    assert ok.status_code == 200

    too_long = client.post("/ask", json={"question": "问" * 501})
    assert too_long.status_code == 422
    detail = too_long.json()["detail"]
    assert any("question" in err["loc"] for err in detail)

def test_ask_busy(fake_ask, monkeypatch):
    async def boom(question, chunks):
        raise LLMBusyError("排队超时")

    monkeypatch.setattr(rag, "answer", boom)

    response = client.post("/ask", json={"question": "随便问点什么"})
    assert response.status_code == 503
    assert response.json()["detail"] == "服务繁忙，请稍后重试"