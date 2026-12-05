from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
from urllib.parse import parse_qsl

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
app = FastAPI(title="NEXUS Mobile API", version="0.1.0")


def verify_telegram_webapp_data(init_data: str, bot_token: str, max_age_seconds: int = 86400) -> dict:
    """Verify Telegram WebApp initData per Telegram's HMAC-SHA-256 scheme."""
    if not bot_token:
        raise HTTPException(status_code=503, detail="Telegram authentication is not configured")
    values = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = values.pop("hash", None)
    if not received_hash:
        raise HTTPException(status_code=401, detail="Missing Telegram signature")
    data_check_string = "\\n".join(f"{key}={value}" for key, value in sorted(values.items()))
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


@app.get("/health")
async def health():
    return {"status": "ok", "service": "nexus-mobile-api", "version": "0.1.0"}


@app.post("/api/v1/auth/telegram")
async def telegram_login(x_telegram_init_data: str = Header(default="", alias="X-Telegram-Init-Data")):
    if not x_telegram_init_data:
        raise HTTPException(status_code=401, detail="Telegram init data is required")
    if not settings.app_secret_key or len(settings.app_secret_key) < 32:
        raise HTTPException(status_code=503, detail="App session signing key is not configured")
    user = verify_telegram_webapp_data(x_telegram_init_data, settings.telegram_bot_token)
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user["id"]),
        "iat": now,
        "exp": now + timedelta(hours=12),
        "iss": "nexus-mobile-api",
        "aud": "nexus-mobile",
    }
    token = jwt.encode(payload, settings.app_secret_key, algorithm="HS256")
    return {"access_token": token, "token_type": "bearer", "expires_in": 43200}


@app.get("/api/v1/me")
async def current_player(authorization: str = Header(default="")):
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer session required")
    if not settings.app_secret_key:
        raise HTTPException(status_code=503, detail="App session signing key is not configured")
    token = authorization.removeprefix("Bearer ").strip()
    try:
        claims = jwt.decode(token, settings.app_secret_key, algorithms=["HS256"], audience="nexus-mobile", issuer="nexus-mobile-api")
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired app session") from exc
    # Deliberately do not fabricate balances or read/write the bot database.
    # This endpoint becomes a read-through adapter after the bot API contract is verified.
    if not settings.nexus_bot_api_base_url or not settings.nexus_bot_api_shared_secret:
        raise HTTPException(status_code=503, detail="NEXUS account sync is not configured yet")
    raise HTTPException(status_code=501, detail="NEXUS bot API adapter is pending contract verification", headers={"X-NEXUS-TELEGRAM-USER-ID": str(claims["sub"])})
