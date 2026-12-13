"""Kuvasz REST API client."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

import aiohttp

if TYPE_CHECKING:
    from collections.abc import Sequence

    from .monitor_types import MonitorType

_LOGGER = logging.getLogger(__name__)

_HTTP_UNAUTHORIZED = 401
_HTTP_NOT_FOUND = 404
_HTTP_CLIENT_ERROR = 400
_REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=10)
# The first page asked for; a longer list is fetched again in one bigger page.
_PAGE_SIZE = 500


class KuvaszApiError(Exception):
    """Raised when a Kuvasz API request fails."""


class KuvaszAuthError(KuvaszApiError):
    """Raised when the API key is invalid or missing."""


class KuvaszNotFoundError(KuvaszApiError):
    """Raised when the requested endpoint or resource does not exist."""


class KuvaszClient:
    """HTTP client for the Kuvasz Uptime REST API."""

    def __init__(
        self,
        host: str,
        session: aiohttp.ClientSession,
        api_key: str | None = None,
    ) -> None:
        """Initialize the client with a host, optional API key and shared session."""
        self._base_url = host.rstrip("/")
        self._headers = {"X-API-KEY": api_key} if api_key else {}
        self._session = session
        # Whether the instance serves the paged v3 lists (Kuvasz 4.6.0+). None
        # until the first list request tells, so older instances are probed once.
        self._paged_lists: bool | None = None

    async def _get(self, path: str, params: dict[str, str] | None = None) -> Any:
        url = f"{self._base_url}{path}"
        try:
            async with self._session.get(
                url, headers=self._headers, params=params, timeout=_REQUEST_TIMEOUT
            ) as resp:
                if resp.status == _HTTP_UNAUTHORIZED:
                    msg = "Invalid API key"
                    raise KuvaszAuthError(msg)
                if resp.status == _HTTP_NOT_FOUND:
                    msg = f"Not found: {path}"
                    raise KuvaszNotFoundError(msg)
                if resp.status >= _HTTP_CLIENT_ERROR:
                    msg = f"API error {resp.status} for {path}"
                    raise KuvaszApiError(msg)
                return await resp.json()
        except aiohttp.ClientError as err:
            msg = f"Connection error: {err}"
            raise KuvaszApiError(msg) from err
        except TimeoutError as err:
            msg = "Request timed out"
            raise KuvaszApiError(msg) from err
        except ValueError as err:
            # A JSON content type with a body that isn't JSON (e.g. a proxy's page).
            msg = f"Invalid JSON response for {path}"
            raise KuvaszApiError(msg) from err

    async def _patch(self, path: str, data: dict[str, Any]) -> None:
        url = f"{self._base_url}{path}"
        try:
            async with self._session.patch(
                url, headers=self._headers, json=data, timeout=_REQUEST_TIMEOUT
            ) as resp:
                if resp.status == _HTTP_UNAUTHORIZED:
                    msg = "Invalid API key"
                    raise KuvaszAuthError(msg)
                if resp.status >= _HTTP_CLIENT_ERROR:
                    msg = f"API error {resp.status} for {path}"
                    raise KuvaszApiError(msg)
        except aiohttp.ClientError as err:
            msg = f"Connection error: {err}"
            raise KuvaszApiError(msg) from err
        except TimeoutError as err:
            msg = "Request timed out"
            raise KuvaszApiError(msg) from err

    async def get_settings(self) -> dict[str, Any]:
        """Return the Kuvasz instance settings."""
        settings: dict[str, Any] = await self._get("/api/v2/settings")
        return settings

    async def get_monitors(self, monitor_type: MonitorType) -> list[dict[str, Any]]:
        """
        Return all monitors of the given type.

        Uses the paged v3 list, and falls back to the deprecated v2 one on an
        instance that predates it. Which one works is remembered.
        """
        if self._paged_lists is not False:
            try:
                monitors = await self._get_whole_list(monitor_type.paged_api_path)
            except KuvaszNotFoundError, KuvaszAuthError:
                if self._paged_lists:
                    raise
                # An instance older than 4.6.0 doesn't route /api/v3 at all, and
                # Kuvasz answers an unrouted /api path with 401, not 404, even
                # when the key is valid. The v2 list tells the two cases apart:
                # it raises KuvaszAuthError itself if the key is really wrong.
                legacy: list[dict[str, Any]] = await self._get(monitor_type.api_path)
                _LOGGER.debug("No paged monitor lists, falling back to the v2 lists")
                self._paged_lists = False
                return legacy
            self._paged_lists = True
            return monitors
        v2_monitors: list[dict[str, Any]] = await self._get(monitor_type.api_path)
        return v2_monitors

    async def _get_whole_list(self, path: str) -> list[dict[str, Any]]:
        """
        Return every item of a paged v3 list, from one consistent page.

        Walking the pages isn't safe: they're cut by offset, so a monitor
        deleted between two requests shifts the next page back, and one monitor
        is never seen, which would remove its device. Kuvasz doesn't cap the page
        size, so when the first page isn't the whole list, the whole list is
        asked for again in a single page, with room for monitors added meanwhile.
        """
        data = await self._get_page(path, _PAGE_SIZE)
        if data.get("totalPages", 0) > 1:
            data = await self._get_page(path, data.get("totalCount", 0) + _PAGE_SIZE)
            if data.get("totalPages", 0) > 1:
                msg = f"Could not fetch {path} in a single page"
                raise KuvaszApiError(msg)
        result: list[dict[str, Any]] = data.get("result") or []
        return result

    async def _get_page(self, path: str, size: int) -> dict[str, Any]:
        data = await self._get(
            path,
            params={
                "page": "1",
                "size": str(size),
                "sortedBy": "ID",
                "sortOrder": "ASC",
            },
        )
        if not isinstance(data, dict):
            msg = f"Unexpected response for {path}"
            raise KuvaszApiError(msg)
        return data

    async def patch_monitor(
        self, monitor_type: MonitorType, monitor_id: int, data: dict[str, Any]
    ) -> None:
        """Patch a monitor of the given type with the given fields."""
        await self._patch(f"{monitor_type.api_path}/{monitor_id}", data)

    async def get_monitor_stats(
        self, monitor_type: MonitorType, monitor_id: int, period: str
    ) -> dict[str, Any]:
        """Return statistics for a monitor over the given period."""
        stats: dict[str, Any] = await self._get(
            f"{monitor_type.api_path}/{monitor_id}/stats", params={"period": period}
        )
        return stats

    async def get_all_monitors(
        self, monitor_types: Sequence[MonitorType]
    ) -> list[dict[str, Any]]:
        """
        Fetch every monitor of the given types and tag each with its type.

        Callers pass only the types the instance actually supports, so any
        failure here is a real one and is raised rather than swallowed.
        """
        results = await asyncio.gather(
            *(self.get_monitors(m) for m in monitor_types), return_exceptions=True
        )

        # A rejected key must win over other failures so that it triggers reauth.
        for result in results:
            if isinstance(result, KuvaszAuthError):
                raise result

        monitors: list[dict[str, Any]] = []
        for monitor_type, result in zip(monitor_types, results, strict=True):
            if isinstance(result, BaseException):
                msg = f"Failed to fetch {monitor_type.key} monitors: {result}"
                raise KuvaszApiError(msg) from result
            for m in result:
                m["_type"] = monitor_type.key
            monitors.extend(result)
        return monitors
