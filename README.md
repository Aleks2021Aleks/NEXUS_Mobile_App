# NEXUS Mobile

Official NEXUS mobile application for iOS and Android.

## Architecture
- `mobile/`: Flutter client (single codebase for iOS and Android).
- `backend/`: independent FastAPI service.
- The existing NEXUS Telegram Bot remains the source of truth for player identity, Points, NEXUS balances, levels, referrals, tasks, rewards, keys and Gold Reactor state.
- The mobile backend must access bot data through a documented, authenticated API. Do not create a second wallet or independently mutate game balances.

## Safety boundaries
- This repository and its Railway service are separate from `NEXUS_Bot_V3`.
- Never commit bot tokens, API secrets, signing keys or production database credentials.
- No live economy or payment operation is enabled in this initial scaffold.
- Telegram WebApp init data must be verified server-side before issuing an app session.
- Any integration requiring changes to the existing bot must be reviewed and approved separately.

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
flutter pub get
flutter run
```

The Flutter platform folders can be generated locally with `flutter create . --platforms=android,ios` from this directory if they are not present.

## Current status
Initial project scaffold. Live NEXUS account linking is intentionally disabled until the existing bot API contract and authentication method are inspected and agreed.
