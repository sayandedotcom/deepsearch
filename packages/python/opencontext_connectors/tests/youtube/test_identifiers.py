import pytest
from opencontext_connector_sdk import ConnectorExecutionError
from opencontext_connectors.youtube.identifiers import parse_channel_ref, parse_video_id


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://youtu.be/dQw4w9WgXcQ?t=2", "dQw4w9WgXcQ"),
        ("https://youtube.com/shorts/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://youtube.com/live/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://youtube.com/embed/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
    ],
)
def test_parse_video_id(value: str, expected: str) -> None:
    assert parse_video_id(value) == expected


def test_parse_channel_references() -> None:
    channel_id = "UC_x5XG1OV2P6uZZ5FSM9Ttw"
    assert parse_channel_ref(channel_id) == ("id", channel_id)
    assert parse_channel_ref("@GoogleDevelopers") == ("forHandle", "GoogleDevelopers")
    assert parse_channel_ref("https://youtube.com/user/GoogleDevelopers") == (
        "forUsername",
        "GoogleDevelopers",
    )


def test_rejects_ambiguous_custom_channel_url() -> None:
    with pytest.raises(ConnectorExecutionError, match="ambiguous"):
        parse_channel_ref("https://youtube.com/c/GoogleDevelopers")
