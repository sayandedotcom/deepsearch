import pytest
from opencontext_connector_sdk import ConnectorExecutionError
from opencontext_connectors.x.identifiers import parse_list_id, parse_post_id, parse_user_ref


@pytest.mark.parametrize(
    ("ref", "post_id"),
    [
        ("1234567890", "1234567890"),
        ("https://x.com/openai/status/1234567890", "1234567890"),
        ("https://twitter.com/openai/statuses/1234567890", "1234567890"),
    ],
)
def test_parse_post_id(ref: str, post_id: str) -> None:
    assert parse_post_id(ref) == post_id


@pytest.mark.parametrize(
    ("ref", "expected"),
    [
        ("2244994945", ("id", "2244994945")),
        ("@OpenAI", ("username", "OpenAI")),
        ("https://x.com/OpenAI", ("username", "OpenAI")),
    ],
)
def test_parse_user_ref(ref: str, expected: tuple[str, str]) -> None:
    assert parse_user_ref(ref) == expected


def test_parse_list_id_from_url() -> None:
    assert parse_list_id("https://x.com/i/lists/1234567890") == "1234567890"


def test_rejects_ambiguous_list_slug() -> None:
    with pytest.raises(ConnectorExecutionError):
        parse_list_id("https://x.com/openai/lists/research")
