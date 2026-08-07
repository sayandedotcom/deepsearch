import asyncio
import json
import random
from typing import Any

import httpx
from opencontext_connector_sdk import ConnectorExecutionError

from opencontext_connectors.shared.professional_data.config import ProfessionalConfig
from opencontext_connectors.shared.professional_data.providers.crustdata_errors import (
    provider_error,
)


class CrustdataClient:
    def __init__(
        self,
        config: ProfessionalConfig,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.config = config
        self._http = http_client
        self._owns_client = http_client is None

    async def close(self) -> None:
        if self._owns_client and self._http is not None:
            await self._http.aclose()

    async def post(self, path: str, payload: dict[str, Any]) -> tuple[Any, dict[str, str]]:
        if not self.config.api_key:
            raise ConnectorExecutionError(
                "credential_missing", "A Crustdata API key is required."
            )
        base_url = (self.config.api_base_url or "https://api.crustdata.com").rstrip("/")
        if self._http is None:
            self._http = httpx.AsyncClient(timeout=self.config.timeout_seconds)
        headers = {
            "authorization": f"Bearer {self.config.api_key}",
            "content-type": "application/json",
            "x-api-version": self.config.api_version,
        }
        attempts = self.config.max_retries + 1
        for attempt in range(1, attempts + 1):
            try:
                response = await self._http.post(
                    f"{base_url}/{path.lstrip('/')}", json=payload, headers=headers
                )
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                if attempt < attempts:
                    await asyncio.sleep(_backoff(attempt, None))
                    continue
                raise ConnectorExecutionError(
                    "upstream_unavailable",
                    "Crustdata API is temporarily unavailable.",
                    retryable=True,
                    details={"attempts": attempt},
                ) from exc
            try:
                body = response.json()
            except (json.JSONDecodeError, ValueError) as exc:
                if response.is_success:
                    raise ConnectorExecutionError(
                        "upstream_schema_changed", "Crustdata API returned invalid JSON."
                    ) from exc
                body = {}
            rate_headers = {
                key.lower(): value
                for key, value in response.headers.items()
                if key.lower()
                in {
                    "x-ratelimit-limit",
                    "x-ratelimit-remaining",
                    "x-ratelimit-reset",
                }
            }
            if response.is_success:
                return body, rate_headers
            error = provider_error(response.status_code, body, attempts=attempt)
            if error.retryable and attempt < attempts:
                await asyncio.sleep(
                    _backoff(
                        attempt,
                        response.headers.get("x-ratelimit-reset")
                        or response.headers.get("Retry-After"),
                    )
                )
                continue
            raise error
        raise AssertionError("unreachable")


def _backoff(attempt: int, retry_after: str | None) -> float:
    if retry_after:
        try:
            return min(max(float(retry_after), 0.0), 60.0)
        except ValueError:
            pass
    return min(0.25 * (2 ** (attempt - 1)) + random.uniform(0, 0.1), 5.0)
