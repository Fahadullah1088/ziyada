# Ziyada prototype

Working pitch build of the new-car bidding marketplace. Arabic is the default, English is the mirror. External systems (Nafath, the card gateway, ZATCA, the DMS) are mocked behind the same flows the pilot will use.

The source lives in this `ziyada/` folder, next to the specification. The database, invoices, and Python environment stay in `~/.local/share/ziyada` so OneDrive does not sync them. `web/node_modules` and `web/.next` stay beside the app, because Next resolves modules from the real path of the build cache.

## Run

```bash
# API
cd backend
export PATH="$HOME/.local/bin:$PATH"
export UV_PROJECT_ENVIRONMENT="$HOME/.local/share/ziyada/venv"
uv run uvicorn ziyada.main:app --reload --port 8000

# Web, in another terminal
cd web
export PATH="$HOME/.local/node/bin:$PATH"
npm run dev
```

Open http://localhost:3000/ar

The demo panel is at http://localhost:3000/ar/demo

## Demo access

Buyer sign-in shows the one-time code on the page. Nafath approves after 5 seconds.

| Persona | Email | Password |
|---|---|---|
| Operator, pricing, approver, finance, fulfilment, compliance, management, admin, demo, consignor | `{role}@demo.ziyada` | `ZiyadaDemo!2026` |

Staff sign-in also asks for the rotating code from http://localhost:8000/api/v1/auth/demo-totp

Ready-made buyers on the demo panel: **Sara** and **Omar**, each with SAR 10,000 security. The pitch car is **ZY-DEMO-01**.

Card `4000000000000002` declines. Any other test number succeeds. Nothing is charged.
