import pytest
from eval import judge


@pytest.fixture
def must_include_question():
    return {"type": "must_include", "keywords": ["切块", "向量"]}


@pytest.fixture
def must_not_include_question():
    return {"type": "must_not_include", "keywords": ["InternLM2-chat-7B", "OpenAI"]}



@pytest.mark.parametrize("answer, expected", [
    ("流程是先切块再向量化", True),
    ("流程是先切块", False),
])
def test_judge_must_include(must_include_question, answer, expected):
    assert judge(must_include_question, answer) == expected

@pytest.mark.parametrize("answer, expected", [
    ("资料里没有相关内容", True),
    ("这个机器人调用的是 OpenAI 的模型", False),
    ("资料里没有说明，只提到不是 OpenAI", False),
])
def test_judge_must_not_include(must_not_include_question, answer, expected):
    assert judge(must_not_include_question, answer) == expected


def test_judge_unknown_type():
    with pytest.raises(ValueError):
        judge({"question": "x", "type": "写错了", "keywords": []}, "回答")


def test_judge_empty_keywords():
    with pytest.raises(ValueError):
        judge({"type": "must_include", "keywords": []}, "回答")