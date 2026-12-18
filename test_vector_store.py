import pytest
from vector_store import cosine

def test_cosine_same_direction():
    assert cosine([1, 0], [1, 0]) == pytest.approx(1.0)


def test_cosine_perpendicular():
    assert cosine([1, 0], [0, 1]) == pytest.approx(0.0)


def test_cosine_opposite_direction():
    assert cosine([1, 0], [-1, 0]) == pytest.approx(-1.0)


def test_cosine_same_direction_different_length():
    assert cosine([2, 0], [3, 0]) == pytest.approx(1.0)


def test_cosine_diagonal():
    assert cosine([1, 0], [1, 1]) == pytest.approx(0.7071, abs=1e-4)


def test_cosine_zero_vector():
    assert cosine([0, 0], [1, 0]) == 0.0