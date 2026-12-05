# NEXUS Mobile

Official NEXUS mobile application for iOS and Android.

## Architecture
- `mobile/`: Flutter client for iOS and Android.
- `backend/`: independent FastAPI service deployed on Railway.
- The existing NEXUS Telegram Bot remains the source of truth for player identity, Points, NEXUS balances, levels, referrals, tasks, rewards, keys and Gold Reactor state.
- The mobile backend uses a read-through adapter to the existing bot API. It does not create a second player wallet or independently mutate game balances.
- The mobile service is deployed separately from the existing bot.

## Safety boundaries
- This repository and its Railway service are separate from `NEXUS_Bot_V3`.
- Never commit bot tokens, OIDC client secrets, API secrets, signing keys or production database credentials.
- No TON, Stars, key purchase or other payment operation is enabled in the mobile app.
- Telegram identity is verified server-side. Mobile sessions are signed by the mobile backend.
- Any future change to the existing bot requires separate review and approval.

## Railway configuration
The `nexus-mobile-api` service needs these variables:

- `APP_SECRET_KEY`: long random secret (already configured on the production service).
- `NEXUS_BOT_API_BASE_URL`: existing bot's public API base URL (already configured).
- `TELEGRAM_BOT_TOKEN`: the same bot token stored as `BOT_TOKEN` on the existing `NEXUS_Bot_V3` Railway service. Copy it directly between Railway variable screens; do not post it in chat or commit it.
- `TELEGRAM_OIDC_CLIENT_ID`: public client ID created for Telegram Login in @BotFather.
- `TELEGRAM_OIDC_CLIENT_SECRET`: confidential Telegram Login client secret from @BotFather.
- `TELEGRAM_OIDC_REDIRECT_URI`: `nexusmobile://oauth/callback`.

In @BotFather, configure Telegram Login for the NEXUS bot and register the redirect URI above. Keep the OIDC client secret only in Railway.

## Backend endpoints
- `GET /health`: service health.
- `GET /api/v1/auth/telegram/config`: public OIDC client configuration.
- `POST /api/v1/auth/telegram/exchange`: exchanges an authorization code using PKCE and verifies Telegram's signed ID token.
- `GET /api/v1/me`: reads the existing bot profile.
- `GET /api/v1/tasks`: reads tasks.
- `GET /api/v1/referrals`: reads referral data.
- `GET /api/v1/gold-reactor`: reads Gold Reactor state.

The mobile backend signs short-lived Telegram WebApp initData server-side when calling the existing bot API. This requires `TELEGRAM_BOT_TOKEN`; the bot database is not accessed directly.

## Development
### Backend
```bash
cd backend
python -m venv .venv
# activate the virtual environment
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Flutter
Install Flutter stable, then:
```bash
cd mobile
flutter create --platforms=android,ios --project-name nexus_mobile .
python3 scripts/configure_platforms.py
flutter pub get
flutter run
```

The CI workflow performs platform generation, configures the Telegram OAuth redirect scheme, analyzes the Flutter app, and builds Android/iOS test artifacts.

## Current status
- Separate Railway backend is deployed and online.
- Authenticated read-through endpoints and native Telegram OIDC exchange are implemented.
- Flutter dashboard reads real profile values when a valid session exists; it never fills balances with demo values.
- Production Telegram OIDC credentials and the bot token still need to be configured before account linking can work.
- Native platform folders and store signing/release configuration are generated/prepared by the mobile build workflow; App Store and Play Store publication is not yet complete.
