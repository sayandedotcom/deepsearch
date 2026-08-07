import json
import os
from typing import Any

from fastapi import FastAPI, Response, status
from opencontext_connector_sdk import ConnectorExecutionError
from opencontext_connectors.crustdata import CrustdataConfig, CrustdataConnector
from opencontext_connectors.crustdata.manifest import manifest as crustdata_manifest
from opencontext_connectors.linkedin import LinkedInConfig, LinkedInConnector
from opencontext_connectors.linkedin.manifest import manifest as linkedin_manifest
from opencontext_connectors.reddit import RedditConfig, RedditConnector
from opencontext_connectors.reddit.manifest import manifest as reddit_manifest
from opencontext_connectors.registry import list_connector_manifests
from opencontext_connectors.shared.professional_data import create_provider
from opencontext_connectors.x import XConfig, XConnector
from opencontext_connectors.x.manifest import manifest as x_manifest
from opencontext_connectors.youtube import YouTubeConfig, YouTubeConnector
from opencontext_connectors.youtube.manifest import manifest as youtube_manifest

app = FastAPI(
    title="OpenContext API",
    version="0.1.0",
    description="Open-source MCP connector gateway.",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready")
def ready(response: Response) -> dict[str, Any]:
    connectors: dict[str, Any] = {}
    for connector_id, config_factory in (
        ("youtube", YouTubeConfig.from_env),
        ("x", XConfig.from_env),
        ("reddit", RedditConfig.from_env),
    ):
        try:
            config = config_factory()
            if isinstance(config, LinkedInConfig):
                config.validate(
                    community=(config.community_enabled and config.community_management_approved)
                )
            else:
                config.validate()
            connectors[connector_id] = {"status": "ready"}
        except ConnectorExecutionError as exc:
            connectors[connector_id] = exc.to_dict()
        except (TypeError, ValueError) as exc:
            connectors[connector_id] = {
                "code": "invalid_input",
                "message": f"Invalid {connector_id} connector configuration.",
                "retryable": False,
                "details": {"reason": str(exc)},
            }
    _optional_connector_readiness(connectors)
    if any(item.get("code") for item in connectors.values()):
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "not_ready", "connectors": connectors}
    return {"status": "ready", "connectors": connectors}


@app.get("/connectors")
def connectors() -> dict[str, list[dict[str, object]]]:
    return {"connectors": [manifest.to_dict() for manifest in list_connector_manifests()]}


@app.get("/mcp")
def mcp_info() -> dict[str, str]:
    return {
        "status": "ready",
        "message": "Send MCP JSON-RPC requests to POST /mcp.",
    }


@app.post("/mcp")
async def mcp(request: dict[str, Any]) -> dict[str, Any]:
    """Minimal stateless Streamable HTTP MCP endpoint for public connectors."""
    request_id = request.get("id")
    method = request.get("method")
    if request.get("jsonrpc") != "2.0" or not isinstance(method, str):
        return _rpc_error(request_id, -32600, "Invalid Request")
    if method == "initialize":
        return _rpc_result(
            request_id,
            {
                "protocolVersion": "2025-03-26",
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "opencontext", "version": "0.1.0"},
            },
        )
    if method == "ping":
        return _rpc_result(request_id, {})
    if method == "tools/list":
        manifests = _executable_manifests()
        return _rpc_result(
            request_id,
            {
                "tools": [
                    {
                        "name": tool.name,
                        "description": tool.description,
                        "inputSchema": tool.input_schema or _empty_input_schema(),
                    }
                    for manifest in manifests
                    for tool in manifest.tools
                ]
            },
        )
    if method == "tools/call":
        params = request.get("params")
        if not isinstance(params, dict) or not isinstance(params.get("name"), str):
            return _rpc_error(request_id, -32602, "Invalid params")
        arguments = params.get("arguments", {})
        try:
            connector = _connector_for_tool(params["name"])
        except ConnectorExecutionError as exc:
            return _connector_error_result(request_id, exc)
        try:
            result = await connector.execute(params["name"], arguments)
            payload = result.to_dict()
            return _rpc_result(
                request_id,
                {
                    "content": [{"type": "text", "text": json.dumps(payload)}],
                    "structuredContent": payload,
                    "isError": False,
                },
            )
        except ConnectorExecutionError as exc:
            return _connector_error_result(request_id, exc)
        finally:
            await connector.close()
    return _rpc_error(request_id, -32601, "Method not found")


def _youtube_connector() -> YouTubeConnector:
    factory = getattr(app.state, "youtube_connector_factory", YouTubeConnector)
    return factory()


def _x_connector() -> XConnector:
    factory = getattr(app.state, "x_connector_factory", XConnector)
    return factory()


def _reddit_connector() -> RedditConnector:
    factory = getattr(app.state, "reddit_connector_factory", RedditConnector)
    return factory()


def _linkedin_connector() -> LinkedInConnector:
    factory = getattr(app.state, "linkedin_connector_factory", LinkedInConnector)
    return factory()


def _crustdata_connector() -> CrustdataConnector:
    factory = getattr(app.state, "crustdata_connector_factory", None)
    if factory is not None:
        return factory()
    config = CrustdataConfig.from_env()
    return CrustdataConnector(config, create_provider(config))


def _connector_for_tool(tool: str) -> Any:
    factories = {
        "youtube": _youtube_connector,
        "x": _x_connector,
        "reddit": _reddit_connector,
        "linkedin": _linkedin_connector,
        "crustdata": _crustdata_connector,
    }
    for manifest in _executable_manifests():
        if any(candidate.name == tool for candidate in manifest.tools):
            factory = factories.get(manifest.id)
            if factory is not None:
                return factory()
    raise ConnectorExecutionError("invalid_input", f"Unknown connector tool: {tool}.")


def _executable_manifests() -> list[Any]:
    manifests = [
        youtube_manifest(os.getenv("YOUTUBE_ACCESS_MODE", "official_public")),
        x_manifest(os.getenv("X_ACCESS_MODE", "official_public")),
        reddit_manifest(
            os.getenv("REDDIT_ACCESS_MODE", "official_public"),
            enable_user_history=_env_bool("REDDIT_ENABLE_USER_HISTORY"),
        ),
    ]
    linkedin_enabled = _env_bool("LINKEDIN_ENABLED")
    crustdata_enabled = _env_bool("CRUSTDATA_ENABLED")
    isolation_approved = _env_bool("LINKEDIN_CRUSTDATA_ISOLATION_APPROVED")
    if linkedin_enabled and (not crustdata_enabled or isolation_approved):
        try:
            config = LinkedInConfig.from_env()
            community_enabled = config.community_enabled and config.community_management_approved
            config.validate(community=community_enabled)
        except (ConnectorExecutionError, TypeError, ValueError):
            pass
        else:
            manifests.append(
                linkedin_manifest(
                    config.access_mode,
                    enable_community_management=community_enabled,
                )
            )
    if crustdata_enabled and (not linkedin_enabled or isolation_approved):
        try:
            config = CrustdataConfig.from_env()
            config.validate()
            if hasattr(app.state, "crustdata_connector_factory"):
                capabilities = config.capabilities
            else:
                provider = create_provider(config)
                capabilities = config.capabilities & provider.capabilities
        except (ConnectorExecutionError, TypeError, ValueError):
            pass
        else:
            manifests.append(crustdata_manifest(capabilities))
    return manifests


def _optional_connector_readiness(connectors: dict[str, Any]) -> None:
    linkedin_enabled = _env_bool("LINKEDIN_ENABLED")
    crustdata_enabled = _env_bool("CRUSTDATA_ENABLED")
    isolation_approved = _env_bool("LINKEDIN_CRUSTDATA_ISOLATION_APPROVED")
    if linkedin_enabled and crustdata_enabled and not isolation_approved:
        error = {
            "code": "access_not_approved",
            "message": "LinkedIn/Crustdata isolation review is required.",
            "retryable": False,
            "details": {},
        }
        connectors["linkedin"] = error
        connectors["crustdata"] = error.copy()
        return
    for connector_id, enabled, config_factory in (
        ("linkedin", linkedin_enabled, LinkedInConfig.from_env),
        ("crustdata", crustdata_enabled, CrustdataConfig.from_env),
    ):
        if not enabled:
            connectors[connector_id] = {"status": "disabled"}
            continue
        try:
            config = config_factory()
            config.validate()
            if connector_id == "crustdata" and not hasattr(
                app.state, "crustdata_connector_factory"
            ):
                provider = create_provider(config)
                if not (config.capabilities & provider.capabilities):
                    raise ConnectorExecutionError(
                        "capability_unavailable",
                        "The Crustdata adapter exposes no enabled capabilities.",
                    )
            connectors[connector_id] = {"status": "ready"}
        except ConnectorExecutionError as exc:
            connectors[connector_id] = exc.to_dict()
        except (TypeError, ValueError) as exc:
            connectors[connector_id] = {
                "code": "invalid_input",
                "message": f"Invalid {connector_id} connector configuration.",
                "retryable": False,
                "details": {"reason": str(exc)},
            }


def _env_bool(name: str) -> bool:
    return os.getenv(name, "false").strip().lower() in {"1", "true", "yes", "on"}


def _connector_error_result(request_id: Any, exc: ConnectorExecutionError) -> dict[str, Any]:
    payload = {"error": exc.to_dict()}
    return _rpc_result(
        request_id,
        {
            "content": [{"type": "text", "text": json.dumps(payload)}],
            "structuredContent": payload,
            "isError": True,
        },
    )


def _empty_input_schema() -> dict[str, Any]:
    return {"type": "object", "properties": {}, "additionalProperties": False}


def _rpc_result(request_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _rpc_error(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}
