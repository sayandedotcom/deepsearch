import json
from typing import Any

from fastapi import FastAPI, Response, status
from opencontext_connector_sdk import ConnectorExecutionError
from opencontext_connectors.registry import list_connector_manifests
from opencontext_connectors.youtube import YouTubeConfig, YouTubeConnector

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
    try:
        YouTubeConfig.from_env().validate()
    except ConnectorExecutionError as exc:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "not_ready", "connectors": {"youtube": exc.to_dict()}}
    return {"status": "ready", "connectors": {"youtube": {"status": "ready"}}}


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
    """Minimal stateless Streamable HTTP MCP endpoint for the YouTube proof."""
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
        youtube = next(item for item in list_connector_manifests() if item.id == "youtube")
        return _rpc_result(
            request_id,
            {
                "tools": [
                    {
                        "name": tool.name,
                        "description": tool.description,
                        "inputSchema": tool.input_schema,
                    }
                    for tool in youtube.tools
                ]
            },
        )
    if method == "tools/call":
        params = request.get("params")
        if not isinstance(params, dict) or not isinstance(params.get("name"), str):
            return _rpc_error(request_id, -32602, "Invalid params")
        arguments = params.get("arguments", {})
        connector = _youtube_connector()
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
            payload = {"error": exc.to_dict()}
            return _rpc_result(
                request_id,
                {
                    "content": [{"type": "text", "text": json.dumps(payload)}],
                    "structuredContent": payload,
                    "isError": True,
                },
            )
        finally:
            await connector.close()
    return _rpc_error(request_id, -32601, "Method not found")


def _youtube_connector() -> YouTubeConnector:
    factory = getattr(app.state, "youtube_connector_factory", YouTubeConnector)
    return factory()


def _rpc_result(request_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _rpc_error(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}
