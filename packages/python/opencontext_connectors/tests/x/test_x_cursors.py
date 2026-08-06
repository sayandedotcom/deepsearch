import pytest
from opencontext_connector_sdk import ConnectorExecutionError
from opencontext_connectors.x.cursors import decode_cursor, encode_cursor


def test_cursor_round_trip() -> None:
    filters = {"query": "opencontext", "limit": 25}
    cursor = encode_cursor("x_search_recent_posts", "next", filters)

    assert decode_cursor(cursor, "x_search_recent_posts", filters)["token"] == "next"


def test_cursor_rejects_different_request_shape() -> None:
    cursor = encode_cursor("x_search_recent_posts", "next", {"query": "one", "limit": 25})

    with pytest.raises(ConnectorExecutionError):
        decode_cursor(cursor, "x_search_recent_posts", {"query": "two", "limit": 25})
