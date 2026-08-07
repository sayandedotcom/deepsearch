from opencontext_api.main import connectors


def test_connectors_lists_initial_targets() -> None:
    payload = connectors()

    connector_ids = {item["id"] for item in payload["connectors"]}
    assert connector_ids == {"youtube", "reddit", "x", "linkedin", "crustdata"}
