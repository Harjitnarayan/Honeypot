# TN Police Hackathon 2026 — Agentic AI Interactive Honeypot

Interactive honeypot prototype for cybercrime suspect identification and profiling.
Demo only with test accounts, consenting participants, and our own local test websites.

## Current Status: Phase 1 (Foundation)

Implemented:
- Docker Compose stack (`postgres`, `redis`, `backend`, `frontend`)
- SQLAlchemy 2.0 + Alembic migration `0001_phase1_foundation` with PostgreSQL append-only triggers on `evidence_messages`, `evidence_attachments`, and `audit_logs`
- SHA-256 hash-chained audit log (`GET /api/audit/verify`)
- Fernet credential encryption helper (`MASTER_ENCRYPTION_KEY` from `.env`)
- RBAC authentication (`admin`, `investigator`, `analyst`, `auditor`)
- Case creation & approval-gated engagement workflow (accounts, objective, scope)
- Instant global kill switch & per-case control modes (`auto`, `paused`, `human_takeover`, `killed`) stored in Redis + PostgreSQL with live WebSocket broadcasts
- Common `BaseConnector` interface & honest connector status registry (no faked live statuses)
- React + Vite + Tailwind + WebSockets dashboard shell using the exact 6 theme tokens (`ink`, `navy`, `royal`, `lime`, `white`, `danger`)

## Quick Start

1. Copy `.env.example` to `.env` and fill in secrets:
   - `POSTGRES_PASSWORD`
   - `JWT_SECRET_KEY`
   - `MASTER_ENCRYPTION_KEY` (generate with `cryptography.fernet.Fernet.generate_key()`)
   - `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD`
2. Start with Docker Compose:
   ```bash
   docker compose up --build
   ```
   - Backend API: `http://localhost:8000` (docs at `/docs`)
   - Frontend UI: `http://localhost:5173`

## Running Tests

Backend (pytest with in-memory SQLite + FakeRedis):
```bash
cd backend
pip install -e ".[dev]"
pytest -v
```

Frontend (TypeScript + Vite build):
```bash
cd frontend
npm install
npm run build
```
