import asyncio
import json
import random
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import httpx
from opencontext_connector_sdk import ConnectorExecutionError

from opencontext_connectors.x.config import XConfig
from opencontext_connectors.x.errors import provider_error


class XClient:
    def __init__(self, config: XConfig, http_client: httpx.AsyncClient | None = None) -> None:
        self.config = config
        self._http = http_client or httpx.AsyncClient(timeout=config.timeout_seconds)
        self._owns_client = http_client is None

    async def close(self) -> None:
        if self._owns_client:
            await self._http.aclose()

    async def get(self, path: str, **params: Any) -> tuple[dict[str, Any], dict[str, str]]:
        self.config.validate()
        query = {key: value for key, value in params.items() if value is not None}
        headers = {"Authorization": f"Bearer {self.config.bearer_token}"}
        attempts = self.config.max_retries + 1
        for attempt in range(1, attempts + 1):
            try:
                response = await self._http.get(
                    f"{self.config.api_base_url}/{path.lstrip('/')}",
                    params=query,
                    headers=headers,
                )
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                if attempt < attempts:
                    await asyncio.sleep(self._backoff(attempt, None))
                    continue
                raise ConnectorExecutionError(
                    "upstream_unavailable",
                    "X API is temporarily unavailable.",
                    retryable=True,
                    details={"attempts": attempt},
                ) from exc
            try:
                payload = response.json()
            except json.JSONDecodeError as exc:
                raise ConnectorExecutionError(
                    "upstream_schema_changed", "X API returned an invalid response."
                ) from exc
            rate = {
                key: value
                for key, value in response.headers.items()
                if key.lower() in {"x-rate-limit-limit", "x-rate-limit-remaining", "x-rate-limit-reset"}
            }
            if response.is_success:
                if not isinstance(payload, dict):
                    raise ConnectorExecutionError(
                        "upstream_schema_changed", "X API returned an invalid response."
                    )
                return payload, rate
            error = provider_error(response.status_code, payload, attempts=attempt)
            if error.retryable and attempt < attempts:
                await asyncio.sleep(self._backoff(attempt, response.headers.get("Retry-After")))
                continue
            raise error
        raise AssertionError("unreachable")

    @staticmethod
    def _backoff(attempt: int, retry_after: str | None) -> float:
        if retry_after:
            try:
                return min(float(retry_after), 60.0)
            except ValueError:
                try:
                    target = parsedate_to_datetime(retry_after)
                    return max(0.0, min((target - datetime.now(timezone.utc)).total_seconds(), 60.0))
                except (TypeError, ValueError):
                    pass
        return min(0.25 * (2 ** (attempt - 1)) + random.uniform(0, 0.1), 5.0)
