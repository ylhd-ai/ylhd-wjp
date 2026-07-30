"""WeChat Work (企业微信) self-built app message push API client."""
import httpx
from app.config import get_settings

WECOM_TOKEN_URL = "https://qyapi.weixin.qq.com/cgi-bin/gettoken"
WECOM_SEND_URL = "https://qyapi.weixin.qq.com/cgi-bin/message/send"


async def get_access_token() -> str:
    """Obtain an access_token from WeChat Work API.

    Tokens are NOT cached here; a Redis-backed cache should be
    added in production (Phase 5 deployment layer).
    """
    settings = get_settings()
    if not settings.wecom_corpid or not settings.wecom_secret:
        raise RuntimeError("WeChat Work credentials not configured")

    async with httpx.AsyncClient() as client:
        resp = await client.get(
            WECOM_TOKEN_URL,
            params={"corpid": settings.wecom_corpid, "corpsecret": settings.wecom_secret},
            timeout=10.0,
        )
        data = resp.json()
        if data.get("errcode") != 0:
            raise RuntimeError(
                f"WeChat token error: {data.get('errmsg', 'unknown')} "
                f"(errcode={data.get('errcode')})"
            )
        return data["access_token"]


async def send_textcard(
    touser: str,
    title: str,
    description: str,
    url: str,
    btntxt: str = "查看详情",
) -> dict:
    """Send a textcard message to a user via WeChat Work.

    Args:
        touser: WeChat UserID (single user or pipe-delimited list)
        title: Card title
        description: HTML-formatted card body
        url: Link target when card is clicked
        btntxt: Button label

    Returns:
        API response dict (errcode == 0 on success).
    """
    settings = get_settings()
    token = await get_access_token()

    payload = {
        "touser": touser,
        "msgtype": "textcard",
        "agentid": settings.wecom_agentid,
        "textcard": {
            "title": title,
            "description": description,
            "url": url,
            "btntxt": btntxt,
        },
    }

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            WECOM_SEND_URL,
            params={"access_token": token},
            json=payload,
            timeout=10.0,
        )
        return resp.json()