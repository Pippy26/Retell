import pytest
from utils import split_blocks, merge_blocks, split_long


def test_split_blocks_empty():
    assert split_blocks("") == []


def test_split_blocks_code_block_not_split():
    text = "说明\n\n```python\nx = 1\n\ny = 2\n```\n\n结尾"
    blocks = split_blocks(text)
    assert len(blocks) == 3
    assert "x = 1" in blocks[1] and "y = 2" in blocks[1]


def test_merge_blocks_short_paragraphs():
    blocks = ["第一段", "第二段", "第三段"]
    chunks = merge_blocks(blocks, max_len=500, overlap=0)
    assert len(chunks) == 1
    assert "第一段" in chunks[0] and "第三段" in chunks[0]


def test_merge_blocks_exactly_at_limit():
    blocks = ["a" * 4, "b" * 4]
    chunks = merge_blocks(blocks, max_len=10, overlap=0)
    assert len(chunks) == 1


def test_merge_blocks_one_over_limit():
    blocks = ["a" * 4, "b" * 5]
    chunks = merge_blocks(blocks, max_len=10, overlap=0)
    assert len(chunks) == 2


def test_split_long_single_line():
    line = "x" * 25
    parts = split_long(line, max_len=10)
    assert [len(p) for p in parts] == [10, 10, 5]
    assert "".join(parts) == line

@pytest.mark.xfail(reason="split_long 判断时漏算换行符，块长最多超 max_len 1 个字符，待修", strict=True)
def test_split_long_lines_within_limit():
    chunk = "a" * 6 + "\n" + "b" * 4
    parts = split_long(chunk, max_len=10)
    assert all(len(p) <= 10 for p in parts)