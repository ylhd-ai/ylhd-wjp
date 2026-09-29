"""Small async client for Enterprise WeChat contact APIs."""
from __future__ import annotations

from typing import Any

import httpx

from app.config import get_settings


WECOM_API = "https://qyapi.weixin.qq.com/cgi-bin"


class WeComApiError(RuntimeError):
    """Raised when Enterprise WeChat returns a non-zero errcode."""

    def __init__(self, errcode: int, errmsg: str):
        super().__init__(f"WeCom API error {errcode}: {errmsg}")
        self.errcode = errcode
        self.errmsg = errmsg


class WeComClient:
    def __init__(self, *, client: httpx.AsyncClient | None = None):
        self._client = client
        self._owned_client = client is None

    async def __aenter__(self) -> "WeComClient":
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=15)
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self._owned_client and self._client is not None:
            await self._client.aclose()

    async def _request(self, path: str, *, params: dict[str, Any] | None = None) -> dict[str, Any]:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=15)
        response = await self._client.get(f"{WECOM_API}{path}", params=params)
        response.raise_for_status()
        payload = response.json()
        if int(payload.get("errcode", 0)) != 0:
            raise WeComApiError(int(payload.get("errcode", -1)), str(payload.get("errmsg", "unknown")))
        return payload

    async def get_access_token(self) -> str:
        settings = get_settings()
        secret = settings.wecom_secret
        if not settings.wecom_corpid or not secret:
            raise WeComApiError(-1, "企微 CorpID 或 Secret 未配置")
        payload = await self._request("/gettoken", params={"corpid": settings.wecom_corpid, "corpsecret": secret})
        return str(payload["access_token"])

    async def list_users(self) -> list[dict[str, Any]]:
        token = await self.get_access_token()
        payload = await self._request(
            "/user/list",
            params={"access_token": token, "department_id": 1, "fetch_child": 1},
        )
        summaries = list(payload.get("userlist") or [])
        users: list[dict[str, Any]] = []
        for summary in summaries:
            userid = str(summary.get("userid") or "").strip()
            if not userid:
                continue
            # direct_leader and is_leader_in_dept are returned by the member
            # detail endpoint, not reliably by the department listing API.
            users.append(await self._request(
                "/user/get",
                params={"access_token": token, "userid": userid},
            ))
        return users

    async def get_user(self, userid: str) -> dict[str, Any]:
        token = await self.get_access_token()
        return await self._request("/user/get", params={"access_token": token, "userid": userid})
