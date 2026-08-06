import asyncio
import json
import random
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import httpx
from opencontext_connector_sdk import ConnectorExecutionError, RateLimitObservation

from opencontext_connectors.reddit.config import RedditConfig
from opencontext_connectors.reddit.errors import provider_error
from opencontext_connectors.reddit.rate_limits import parse_rate_limit


@dataclass(frozen=True)
class RedditResponse:
    payload: Any
    rate_limit: RateLimitObservation | None
    data_requests: int
    oauth_requests: int


class RedditClient:
    def __init__(self, config: RedditConfig, http_client: httpx.AsyncClient | None = None) -> None:
        self.config = config
        self._http = http_client or httpx.AsyncClient(timeout=config.timeout_seconds)
        self._owns_client = http_client is None
        self._access_token: str | None = None
        self._token_expires_at = 0.0
        self._token_lock = asyncio.Lock()
        self._more_children_lock = asyncio.Lock()
        self._rate_remaining: float | None = None
        self._rate_reset_at = 0.0

    async def close(self) -> None:
        if self._owns_client:
            await self._http.aclose()

    async def get(self, path: str, *, operation: str, **params: Any) -> RedditResponse:
        if path.lstrip("/") == "api/morechildren":
            async with self._more_children_lock:
                return await self._get(path, operation=operation, params=params)
        return await self._get(path, operation=operation, params=params)

    async def _get(self, path: str, *, operation: str, params: dict[str, Any]) -> RedditResponse:
        self.config.validate()
        self._check_local_rate_limit()
        query = {key: value for key, value in params.items() if value is not None}
        oauth_requests = 0
        data_requests = 0
        refreshed_after_unauthorized = False
        retry_count = 0
        attempt = 0

        while True:
            attempt += 1
            token, token_requests = await self._token()
            oauth_requests += token_requests
            try:
                response = await self._http.get(
                    f"{self.config.api_base_url}/{path.lstrip('/')}",
                    params=query,
                    headers={
                        "Authorization": f"Bearer {token}",
                        "User-Agent": self.config.user_agent or "",
                    },
                )
                data_requests += 1
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                if retry_count < self.config.max_retries:
                    retry_count += 1
                    await asyncio.sleep(self._backoff(attempt, None))
                    continue
                raise ConnectorExecutionError(
                    "upstream_unavailable",
                    "Reddit API is temporarily unavailable.",
                    retryable=True,
                    details={"attempts": attempt},
                ) from exc

            rate_limit = parse_rate_limit(response.headers, operation)
            self._observe_rate_limit(rate_limit)
            payload = self._json(response)
            if response.is_success:
                return RedditResponse(payload, rate_limit, data_requests, oauth_requests)

            if response.status_code == 401 and not refreshed_after_unauthorized:
                self._invalidate_token()
                refreshed_after_unauthorized = True
                continue

            error = provider_error(response.status_code, payload, attempts=attempt)
            if error.retryable and retry_count < self.config.max_retries:
                retry_count += 1
                await asyncio.sleep(self._backoff(attempt, response.headers.get("Retry-After")))
                continue
            raise error

    async def _token(self) -> tuple[str, int]:
        if self._access_token and time.monotonic() < self._token_expires_at:
            return self._access_token, 0
        async with self._token_lock:
            if self._access_token and time.monotonic() < self._token_expires_at:
                return self._access_token, 0
            attempts = self.config.max_retries + 1
            for attempt in range(1, attempts + 1):
                try:
                    response = await self._http.post(
                        self.config.token_url,
                        data={"grant_type": "client_credentials"},
                        auth=httpx.BasicAuth(
                            self.config.client_id or "", self.config.client_secret or ""
                        ),
                        headers={"User-Agent": self.config.user_agent or ""},
                    )
                except (httpx.TimeoutException, httpx.NetworkError) as exc:
                    if attempt < attempts:
                        await asyncio.sleep(self._backoff(attempt, None))
                        continue
                    raise ConnectorExecutionError(
                        "upstream_unavailable",
                        "Reddit OAuth is temporarily unavailable.",
                        retryable=True,
                        details={"attempts": attempt},
                    ) from exc
                payload = self._json(response)
                if response.is_success:
                    token = payload.get("access_token") if isinstance(payload, dict) else None
                    expires_in = payload.get("expires_in") if isinstance(payload, dict) else None
                    if not isinstance(token, str) or not token:
                        raise ConnectorExecutionError(
                            "upstream_schema_changed", "Reddit OAuth returned an invalid token."
                        )
                    try:
                        lifetime = max(float(expires_in), 1.0)
                    except (TypeError, ValueError):
                        lifetime = 3600.0
                    self._access_token = token
                    self._token_expires_at = time.monotonic() + max(lifetime - 30.0, 1.0)
                    return token, attempt
                error = provider_error(response.status_code, payload, attempts=attempt)
                if error.retryable and attempt < attempts:
                    await asyncio.sleep(self._backoff(attempt, response.headers.get("Retry-After")))
                    continue
                raise error
        raise AssertionError("unreachable")

    def _check_local_rate_limit(self) -> None:
        if (
            self._rate_remaining is not None
            and self._rate_remaining <= 0
            and time.monotonic() < self._rate_reset_at
        ):
            raise ConnectorExecutionError(
                "rate_limited",
                "Reddit API rate limit is exhausted.",
                retryable=True,
                details={"retry_after_seconds": max(self._rate_reset_at - time.monotonic(), 0.0)},
            )

    def _observe_rate_limit(self, observation: RateLimitObservation | None) -> None:
        if observation is None:
            return
        self._rate_remaining = observation.remaining
        if observation.reset_after_seconds is not None:
            self._rate_reset_at = time.monotonic() + observation.reset_after_seconds

    def _invalidate_token(self) -> None:
        self._access_token = None
        self._token_expires_at = 0.0

    @staticmethod
    def _json(response: httpx.Response) -> Any:
        try:
            return response.json()
        except (json.JSONDecodeError, ValueError) as exc:
            raise ConnectorExecutionError(
                "upstream_schema_changed", "Reddit API returned an invalid response."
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
