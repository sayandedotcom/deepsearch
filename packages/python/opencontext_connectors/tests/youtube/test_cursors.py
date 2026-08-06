import pytest
from opencontext_connector_sdk import ConnectorExecutionError
from opencontext_connectors.youtube.cursors import decode_cursor, encode_cursor


def test_cursor_round_trip_and_filter_binding() -> None:
    cursor = encode_cursor("youtube_search_videos", "next", {"query": "cats", "limit": 10})
    assert decode_cursor(
        cursor, "youtube_search_videos", {"query": "cats", "limit": 10}
    )["token"] == "next"

    with pytest.raises(ConnectorExecutionError, match="does not match"):
        decode_cursor(cursor, "youtube_search_videos", {"query": "dogs", "limit": 10})
