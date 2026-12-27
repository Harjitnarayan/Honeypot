# Setup Guide — TN Police Hackathon 2026 Interactive Honeypot

## 1. Prerequisites
- Docker Desktop (recommended) **or** Python 3.11+, PostgreSQL 16, Redis 7, Node.js 20+.
- Test accounts only (Telegram Bot from `@BotFather`, Meta Developer WhatsApp sandbox test number, consenting participant accounts).

## 2. Environment Configuration
1. Copy `.env.example` to `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Generate strong secrets:
   ```powershell
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```
3. Fill in `.env`:
   - **Core (Phase 1):** `POSTGRES_PASSWORD`, `JWT_SECRET_KEY`, `MASTER_ENCRYPTION_KEY`, `SEED_ADMIN_EMAIL`, `SEED_ADMIN_PASSWORD`
   - **LLM + Telegram (Phase 2):** `LLM_PROVIDER` (`gemini`/`openai`/`anthropic`/`ollama`), `LLM_MODEL`, `LLM_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET`
   - **WhatsApp Cloud API (Phase 3):** `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_APP_SECRET`
   - **Optional (Phase 7):** Messenger / Instagram / X OAuth tokens (otherwise reported honestly as `Restricted`).

## 3. Run with Docker Compose
```powershell
docker compose up --build
```
- Backend API & OpenAPI docs: `http://localhost:8000/docs`
- Frontend dashboard: `http://localhost:5173`

## 4. Run Tests
```powershell
cd backend
pip install -e ".[dev]"
playwright install chromium
pytest -v
```
Frontend build check:
```powershell
cd frontend
npm install
npm run build
```

## 5. End-to-End Demo Flow
1. Sign in with your seeded investigator account (`LoginPage`).
2. Create a case, submit an **Engagement Approval** covering your test accounts, objective, and scope, then approve it.
3. Send messages from your consenting **Telegram** and **WhatsApp** test numbers (including an unexpected reply and a shared UPI ID like `demo.ring@okaxis`).
4. Demonstrate **Policy Gate** blocking a draft requesting OTP/PIN, and click **Pause** / **Global Kill Switch** to verify instant halt.
5. Open **Correlations**, run scan, show the exact cross-platform UPI ID match as a `pending` link candidate, then click **Approve Link**.
6. Serve `test-sites/shop-a-spa` and `test-sites/shop-b-classic` locally and run `PlaywrightWebConnector.discover_and_send()`, including `captcha-blocked.html` to prove CAPTCHA halt behavior.
7. Open **Profiles** → generate evidence-linked profile; open **Exports** → download **PDF**, **CSV**, and **XLSX** and compare the `X-Export-SHA256` hash against `Get-FileHash`.
8. Open **Audit Log** → click **Verify Chain Integrity**.
