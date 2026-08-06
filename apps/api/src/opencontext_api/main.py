from fastapi import FastAPI
from opencontext_connectors.registry import list_connector_manifests

app = FastAPI(
    title="OpenContext API",
    version="0.1.0",
    description="Open-source MCP connector gateway.",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/connectors")
def connectors() -> dict[str, list[dict[str, object]]]:
    return {"connectors": [manifest.to_dict() for manifest in list_connector_manifests()]}


@app.get("/mcp")
def mcp_placeholder() -> dict[str, str]:
    return {
        "status": "not_implemented",
        "message": "Streamable HTTP MCP transport lands after the first connector contract is stable.",
    }
