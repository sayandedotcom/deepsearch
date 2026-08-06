import pytest
from opencontext_connector_sdk import ConnectorExecutionError
from opencontext_connectors.reddit.identifiers import (
    parse_comment_id,
    parse_post_id,
    parse_subreddit,
    parse_username,
)


@pytest.mark.parametrize(
    ("ref", "expected"),
    [
        ("abc123", "abc123"),
        ("t3_abc123", "abc123"),
        ("https://www.reddit.com/r/python/comments/abc123/example/", "abc123"),
        ("https://redd.it/abc123", "abc123"),
    ],
)
def test_parse_post_id(ref: str, expected: str) -> None:
    assert parse_post_id(ref) == expected


@pytest.mark.parametrize(
    ("ref", "expected"),
    [
        ("t1_def456", "def456"),
        (
            "https://old.reddit.com/r/python/comments/abc123/example/def456/",
            "def456",
        ),
    ],
)
def test_parse_comment_id(ref: str, expected: str) -> None:
    assert parse_comment_id(ref) == expected


def test_parse_community_and_user_urls() -> None:
    assert parse_subreddit("https://www.reddit.com/r/Python/") == "Python"
    assert parse_username("https://www.reddit.com/user/opencontext/") == "opencontext"


def test_rejects_lookalike_domain() -> None:
    with pytest.raises(ConnectorExecutionError):
        parse_post_id("https://reddit.example/r/python/comments/abc123/example")
