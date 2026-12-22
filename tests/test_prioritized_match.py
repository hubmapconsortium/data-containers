import pytest

from utils.utils import prioritized_match

TEST_CASES = [
    ([("full", None)], "case2"),
    ([("full", "tail"), ("foo", "bar")], "case1"),
    ([(None, "tail")], "case3"),
]

# The testing workflow fails if there are no tests at all
def test_prioritized_match():

    val = prioritized_match("full", "anytail", TEST_CASES)
    assert val == "case1"
    val = prioritized_match("foo", "somebar", TEST_CASES)
    assert val == "case1"
    val = prioritized_match("fully", "anytails", TEST_CASES)
    assert val is None
    val = prioritized_match("foo", "barsome", TEST_CASES)
    assert val is None
    val = prioritized_match("full", "other", TEST_CASES)
    assert val == "case2"
    val = prioritized_match("fully", "anytail", TEST_CASES)
    assert val is "case3"
