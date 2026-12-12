"""Reading the trigger channel IDs from .env."""

import pytest

from main import parse_channel_ids


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("123", {123}),
        ("123,456", {123, 456}),
        (" 123 , 456 ", {123, 456}),
        ("123,456,", {123, 456}),  # a trailing comma is fine
        ("123,123", {123}),
    ],
)
def test_parses_channel_ids(raw, expected):
    assert parse_channel_ids(raw) == frozenset(expected)


@pytest.mark.parametrize("raw", ["", "  ", ",", "abc", "123,abc", "123;456", "-5", "12.5", '"123"'])
def test_refuses_anything_but_channel_ids(raw):
    with pytest.raises(ValueError):
        parse_channel_ids(raw)
