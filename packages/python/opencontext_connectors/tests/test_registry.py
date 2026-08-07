from opencontext_connectors.registry import list_connector_manifests


def test_registry_has_target_connectors() -> None:
    manifests = list_connector_manifests()

    assert [manifest.id for manifest in manifests] == [
        "youtube",
        "reddit",
        "x",
        "linkedin",
        "crustdata",
    ]
    assert all(manifest.tools for manifest in manifests)
    linkedin = next(item for item in manifests if item.id == "linkedin")
    crustdata = next(item for item in manifests if item.id == "crustdata")
    assert {tool.name for tool in linkedin.tools} == {"linkedin_get_me"}
    assert all(tool.name.startswith("crustdata_") for tool in crustdata.tools)
