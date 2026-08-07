import asyncio
import json
import random
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import httpx
from opencontext_connector_sdk import ConnectorExecutionError, RateLimitObservation

from opencontext_connectors.linkedin.config import LinkedInConfig
from opencontext_connectors.linkedin.errors import provider_error
from opencontext_connectors.linkedin.oauth import LinkedInTokenProvider
from opencontext_connectors.linkedin.rate_limits import parse_rate_limit


@dataclass(frozen=True)
class LinkedInResponse:
    payload: dict[str, Any]
    requests: int
    rate_limit: RateLimitObservation | None


class LinkedInClient:
    def __init__(
        self,
        config: LinkedInConfig,
        token_provider: LinkedInTokenProvider,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.config = config
        self.token_provider = token_provider
        self._http = http_client or httpx.AsyncClient(timeout=config.timeout_seconds)
        self._owns_client = http_client is None

    async def close(self) -> None:
        if self._owns_client:
            await self._http.aclose()

    async def get(
        self,
        path: str,
        *,
        operation: str,
        versioned: bool = True,
        finder: bool = False,
        **params: Any,
    ) -> LinkedInResponse:
        self.config.validate()
        token = await self.token_provider.access_token()
        query = {key: value for key, value in params.items() if value is not None}
        headers = {
            "Authorization": f"Bearer {token}",
            "X-Restli-Protocol-Version": "2.0.0",
        }
        if versioned:
            headers["Linkedin-Version"] = self.config.api_version
        if finder:
            headers["X-RestLi-Method"] = "FINDER"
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
                    "LinkedIn API is temporarily unavailable.",
                    retryable=True,
                    details={"attempts": attempt},
                ) from exc
            payload = self._json(response)
            rate_limit = parse_rate_limit(response.headers, operation)
            if response.is_success:
                if not isinstance(payload, dict):
                    raise ConnectorExecutionError(
                        "upstream_schema_changed", "LinkedIn API returned an invalid response."
                    )
                return LinkedInResponse(payload, attempt, rate_limit)
            error = provider_error(response.status_code, payload, attempts=attempt)
            retry_after = response.headers.get("Retry-After")
            retryable = error.retryable and response.status_code >= 500
            retryable = retryable or (
                response.status_code == 429 and retry_after is not None
            )
            if retryable and attempt < attempts:
                await asyncio.sleep(self._backoff(attempt, retry_after))
                continue
            raise error
        raise AssertionError("unreachable")

    @staticmethod
    def _json(response: httpx.Response) -> Any:
        try:
            return response.json()
        except (json.JSONDecodeError, ValueError) as exc:
            raise ConnectorExecutionError(
                "upstream_schema_changed", "LinkedIn API returned an invalid response."
            ) from exc

    @staticmethod
    def _backoff(attempt: int, retry_after: str | None) -> float:
        if retry_after:
            try:
                return min(float(retry_after), 60.0)
            except ValueError:
                try:
                    target = parsedate_to_datetime(retry_after)
                    return max(
                        0.0,
                        min((target - datetime.now(timezone.utc)).total_seconds(), 60.0),
                    )
                except (TypeError, ValueError):
                    pass
        return min(0.25 * (2 ** (attempt - 1)) + random.uniform(0, 0.1), 5.0)
