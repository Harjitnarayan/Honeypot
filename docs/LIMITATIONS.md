# Known Limitations & Honest Platform Status

## Platform Connector Restrictions
| Platform | Status | Reason / Official Constraint |
| :--- | :--- | :--- |
| **Telegram Bot API** | Live (when `TELEGRAM_BOT_TOKEN` set) | Bots cannot initiate DMs; consenting user must message first. No historical chat fetch API. `getUpdates` and `setWebhook` are mutually exclusive. |
| **WhatsApp Cloud API** | Live (when sandbox credentials set) | Sandbox test numbers require allowlisted recipients. 24-hour customer service window applies to free-form replies. Webhook needs HTTPS + `X-Hub-Signature-256`. |
| **Playwright Web Agent** | Live (Simulator test sites only) | Strictly limited to approved local test hosts. Stops immediately on CAPTCHA, login walls, or HTTP 429 rate limits. |
| **Meta Messenger** | Restricted / Pending Approval | Requires Meta App Review (`pages_messaging`, `pages_manage_metadata`, `pages_read_engagement`) for non-tester users. 24-hour window applies. |
| **Instagram Messaging API** | Restricted / Pending Approval | Requires Professional IG account linked to a Facebook Page + Meta App Review (`instagram_manage_messages`). 24-hour window applies. |
| **X (Twitter) API v2** | Restricted | Free tier does not include Direct Message endpoints. App-only Bearer token is rejected; OAuth 2.0 user-context token (`dm.read`, `dm.write`) + paid tier required. ~15 req / 15 min per user, 30-day rolling history. |

## Prototype / Environment Notes
- On the build host used to generate this codebase, **Node.js v24.13.0** and **npm 11.6.2** were present (so frontend `tsc && vite build` was verified live), while **Python 3.11+**, **Docker**, and **Playwright Chromium** were not installed — backend `pytest` suites and Alembic migrations should be run once installed locally or via Docker Compose.
- All automated engagements are strictly for consenting test accounts, hackathon sandboxes, and our own demo sites (`test-sites/shop-a-spa`, `test-sites/shop-b-classic`).
- Deterministic Policy Gate and kill-switch checks are enforced in backend code, not only in prompts. However, for real-world deployment, formal legal authorization, HSM/KMS key management, dedicated audit SIEM forwarding, and TLS termination are required.
