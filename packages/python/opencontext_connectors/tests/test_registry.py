from opencontext_connectors.registry import list_connector_manifests


def test_registry_has_target_connectors() -> None:
    manifests = list_connector_manifests()

    assert [manifest.id for manifest in manifests] == ["youtube", "reddit", "x", "linkedin"]
    assert all(manifest.tools for manifest in manifests)
