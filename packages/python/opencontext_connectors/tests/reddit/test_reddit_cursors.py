import pytest
from opencontext_connector_sdk import ConnectorExecutionError
from opencontext_connectors.reddit.cursors import (
    decode_comment_cursor,
    decode_listing_cursor,
    encode_comment_cursor,
    encode_listing_cursor,
)


def test_listing_cursor_round_trip() -> None:
    filters = {"query": "opencontext", "limit": 25}
    cursor = encode_listing_cursor("reddit_search_posts", "t3_next", filters)

    assert decode_listing_cursor(cursor, "reddit_search_posts", filters) == "t3_next"


def test_listing_cursor_rejects_filter_mismatch() -> None:
    cursor = encode_listing_cursor("reddit_search_posts", "t3_next", {"query": "one"})

    with pytest.raises(ConnectorExecutionError):
        decode_listing_cursor(cursor, "reddit_search_posts", {"query": "two"})


def test_comment_cursor_round_trip() -> None:
    cursor = encode_comment_cursor(
        link_id="t3_abc123",
        children=["def456"],
        sort="confidence",
        depth=5,
        include_over_18=False,
    )

    state = decode_comment_cursor(cursor)
    assert state["link_id"] == "t3_abc123"
    assert state["children"] == ["def456"]
