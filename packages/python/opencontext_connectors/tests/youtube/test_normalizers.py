from opencontext_connectors.youtube.normalizers import duration_seconds, normalize_channel


def test_duration_to_seconds() -> None:
    assert duration_seconds("P1DT2H3M4S") == 93784


def test_hidden_subscriber_count_is_not_fabricated() -> None:
    channel = normalize_channel(
        {
            "id": "UC_x5XG1OV2P6uZZ5FSM9Ttw",
            "snippet": {"title": "Example"},
            "statistics": {"hiddenSubscriberCount": True, "subscriberCount": "123"},
        }
    )
    assert channel["subscriber_count"] is None
    assert channel["hidden_subscriber_count"] is True
