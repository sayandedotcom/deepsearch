from opencontext_connectors.registry import list_connector_manifests


def test_worker_can_import_connectors() -> None:
    assert len(list_connector_manifests()) == 5
