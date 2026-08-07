import pytest
from opencontext_connector_sdk import ConnectorExecutionError
from opencontext_connectors.shared.professional_data.config import (
    CORE_CAPABILITIES,
    ProfessionalConfig,
)
from opencontext_connectors.shared.professional_data.identifiers import (
    normalize_domain,
    parse_company_ref,
    parse_person_ref,
)
from opencontext_connectors.shared.professional_data.manifest import manifest


def test_manifest_is_not_branded_as_linkedin_official() -> None:
    connector_manifest = manifest()
    names = {tool.name for tool in connector_manifest.tools}

    assert connector_manifest.id == "professional"
    assert all(name.startswith("professional_") for name in names)
    assert "linkedin_search_professional_profiles" not in names


def test_sensitive_tools_are_absent_from_core_manifest() -> None:
    names = {tool.name for tool in manifest(CORE_CAPABILITIES).tools}

    assert "professional_get_post_engagers" not in names
    assert "professional_get_business_contacts" not in names
    assert "professional_refresh_people" not in names


def test_identifier_parsing_does_not_fetch_or_accept_lookalikes() -> None:
    assert parse_person_ref("https://www.linkedin.com/in/ada-example?trk=test") == (
        "https://www.linkedin.com/in/ada-example"
    )
    assert parse_company_ref("Example.COM") == "example.com"
    assert normalize_domain("www.example.com") == "example.com"

    with pytest.raises(ConnectorExecutionError):
        parse_person_ref("https://linkedin.example/in/ada")


def test_config_rejects_linkedin_as_professional_provider() -> None:
    config = ProfessionalConfig(
        enabled=True,
        provider_id="linkedin",
        contract_review_id="review",
        allowed_purposes=("research",),
        default_purpose="research",
        cursor_secret="x" * 32,
    )

    with pytest.raises(ConnectorExecutionError) as exc:
        config.validate()

    assert exc.value.code == "provider_contract_disabled"
