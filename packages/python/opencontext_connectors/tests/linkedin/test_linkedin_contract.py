import pytest
from opencontext_connector_sdk import ConnectorExecutionError
from opencontext_connectors.linkedin.config import LinkedInConfig
from opencontext_connectors.linkedin.identifiers import parse_organization_id
from opencontext_connectors.linkedin.manifest import manifest


def test_manifest_contains_only_official_capabilities() -> None:
    identity = manifest()
    community = manifest(
        "official_community_development", enable_community_management=True
    )

    assert {tool.name for tool in identity.tools} == {"linkedin_get_me"}
    assert {tool.name for tool in community.tools} == {
        "linkedin_get_me",
        "linkedin_list_administered_organizations",
        "linkedin_get_organization",
    }
    assert not any("search" in tool.name for tool in community.tools)


def test_organization_identifier_is_exact() -> None:
    assert parse_organization_id("123") == "123"
    assert parse_organization_id("urn:li:organization:123") == "123"

    with pytest.raises(ConnectorExecutionError):
        parse_organization_id("https://www.linkedin.com/company/example")


def test_config_is_disabled_and_unapproved_by_default() -> None:
    with pytest.raises(ConnectorExecutionError) as exc:
        LinkedInConfig().validate()

    assert exc.value.code == "access_not_approved"
