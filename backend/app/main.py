from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
from urllib.parse import parse_qsl, urlencode

import httpx
import jwt
from fastapi import FastAPI, Header, HTTPException
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    app_secret_key: str = ""
    telegram_bot_token: str = ""
    nexus_bot_api_base_url: str = ""
    nexus_bot_api_shared_secret: str = ""
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
app = FastAPI(title="NEXUS Mobile API", version="0.2.0")


def verify_telegram_webapp_data(init_data: str, bot_token: str, max_age_seconds: int = 86400) -> dict:
    """Verify Telegram WebApp initData using Telegram's HMAC-SHA-256 scheme."""
    if not bot_token:
        raise HTTPException(status_code=503, detail="Telegram authentication is not configured")
    values = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = values.pop("hash", None)
    if not received_hash:
        raise HTTPException(status_code=401, detail="Missing Telegram signature")
    data_check_string = "\n".join(f"{key}={value}" for key, value in sorted(values.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_hash, received_hash):
        raise HTTPException(status_code=401, detail="Invalid Telegram signature")
    try:
        auth_date = int(values.get("auth_date", "0"))
    except ValueError as exc:
        raise HTTPException(status_code=401, detail="Invalid Telegram auth date") from exc
    now = int(datetime.now(timezone.utc).timestamp())
    if auth_date > now + 60 or now - auth_date > max_age_seconds:
        raise HTTPException(status_code=401, detail="Telegram login data expired")
    try:
        user = json.loads(values.get("user", "{}"))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=401, detail="Invalid Telegram user payload") from exc
    if not isinstance(user, dict) or not user.get("id"):
        raise HTTPException(status_code=401, detail="Telegram user is missing")
    return user


def _issue_session(telegram_user_id: int) -> dict:
    if not settings.app_secret_key or len(settings.app_secret_key) < 32:
        raise HTTPException(status_code=503, detail="App session signing key is not configured")
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(telegram_user_id),
        "iat": now,
        "exp": now + timedelta(hours=12),
        "iss": "nexus-mobile-api",
        "aud": "nexus-mobile",
    }
    token = jwt.encode(payload, settings.app_secret_key, algorithm="HS256")
    return {"access_token": token, "token_type": "bearer", "expires_in": 43200}


def _session_user_id(authorization: str) -> int:
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer session required")
    if not settings.app_secret_key:
        raise HTTPException(status_code=503, detail="App session signing key is not configured")
    token = authorization.removeprefix("Bearer ").strip()
    try:
        claims = jwt.decode(
            token,
            settings.app_secret_key,
            algorithms=["HS256"],
            audience="nexus-mobile",
            issuer="nexus-mobile-api",
        )
        return int(claims["sub"])
    except (jwt.PyJWTError, KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired app session") from exc


def _signed_bot_init_data(telegram_user_id: int) -> str:
    """Create short-lived WebApp initData for the trusted server-to-server bot API call."""
    if not settings.telegram_bot_token:
        raise HTTPException(status_code=503, detail="NEXUS bot connection is not configured")
    user_json = json.dumps(
        {"id": telegram_user_id, "first_name": "NEXUS Mobile"},
        separators=(",", ":"),
        ensure_ascii=False,
    )
    values = {
        "auth_date": str(int(datetime.now(timezone.utc).timestamp())),
        "user": user_json,
    }
    data_check_string = "\n".join(f"{key}={value}" for key, value in sorted(values.items()))
    secret_key = hmac.new(b"WebAppData", settings.telegram_bot_token.encode(), hashlib.sha256).digest()
    values["hash"] = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    return urlencode(values)


async def _proxy_bot_get(path: str, telegram_user_id: int):
    if not settings.nexus_bot_api_base_url:
        raise HTTPException(status_code=503, detail="NEXUS bot API address is not configured")
    init_data = _signed_bot_init_data(telegram_user_id)
    url = settings.nexus_bot_api_base_url.rstrip("/") + path
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(12.0, connect=5.0)) as client:
            response = await client.get(
                url,
                headers={"X-Telegram-Init-Data": init_data, "Accept": "application/json"},
            )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="NEXUS bot API is temporarily unavailable") from exc
    if response.status_code >= 400:
        if response.status_code in (401, 404, 409, 422, 503):
            raise HTTPException(status_code=response.status_code, detail="NEXUS account request was rejected")
        raise HTTPException(status_code=502, detail="NEXUS bot API returned an error")
    try:
        return response.json()
    except ValueError as exc:
        raise HTTPException(status_code=502, detail="NEXUS bot API returned invalid data") from exc


@app.get("/health")
async def health():
    return {"status": "ok", "service": "nexus-mobile-api", "version": "0.2.0"}


@app.post("/api/v1/auth/telegram")
async def telegram_login(x_telegram_init_data: str = Header(default="", alias="X-Telegram-Init-Data")):
    if not x_telegram_init_data:
        raise HTTPException(status_code=401, detail="Telegram init data is required")
    user = verify_telegram_webapp_data(x_telegram_init_data, settings.telegram_bot_token)
    return _issue_session(int(user["id"]))


@app.get("/api/v1/me")
async def current_player(authorization: str = Header(default="")):
    telegram_user_id = _session_user_id(authorization)
    return await _proxy_bot_get("/api/me", telegram_user_id)


@app.get("/api/v1/tasks")
async def current_tasks(authorization: str = Header(default="")):
    telegram_user_id = _session_user_id(authorization)
    return await _proxy_bot_get("/api/my-tasks", telegram_user_id)


@app.get("/api/v1/referrals")
async def current_referrals(authorization: str = Header(default="")):
    telegram_user_id = _session_user_id(authorization)
    return await _proxy_bot_get("/api/referrals", telegram_user_id)


@app.get("/api/v1/gold-reactor")
async def current_gold_reactor(authorization: str = Header(default="")):
    telegram_user_id = _session_user_id(authorization)
    return await _proxy_bot_get("/api/gold-reactor", telegram_user_id)
