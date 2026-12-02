---
name: n8n
description: Trigger and design n8n automations (self-hosted workflow platform, 400+ integrations) from Agent Studio with the n8n_webhook tool — send a JSON payload to a Webhook-triggered workflow and read its response. Use when the user wants automation, asks about n8n, or needs to connect email/sheets/Telegram/CRM actions to the agent.
---

# n8n — fair-code workflow automation

n8n (n8n-io/n8n, Sustainable Use License) is a visual automation platform: nodes for 400+
services (Gmail, Sheets, Telegram, Postgres, OpenAI…), AI Agent nodes, cron triggers, queues.
Self-host with npm or Docker; the Webhook node turns any workflow into an HTTP endpoint.

## Install (user's machine)

```bash
npm install -g n8n && n8n start          # editor on http://localhost:5678
# or
docker run -it --rm -p 5678:5678 -v n8n_data:/home/node/.n8n n8nio/n8n
```

## Connect Agent Studio

Set `N8N_WEBHOOK_BASE_URL` in `.env` or the sidebar keys — e.g. `http://127.0.0.1:5678/webhook`.
Optional auth: `N8N_WEBHOOK_HEADER=X-API-Key` + `N8N_WEBHOOK_TOKEN=…` (matches a *Header Auth*
credential on the Webhook node).

Then call `n8n_webhook(workflow="<path>", payload={...}, method="POST")`:

- `workflow` is the path **after** the base URL: for `…/webhook/daily-report` pass `daily-report`.
- The workflow must be **active** (production URL). `webhook-test/…` only works while listening
  in the editor — a 404 from the tool usually means the workflow is inactive.
- Respond to the caller: add a **Respond to Webhook** node so the tool gets JSON back.

## Designing a workflow for the agent

1. Trigger: Webhook (POST, JSON body). Keep the contract small: `{"city": "…"}`.
2. Do the work (HTTP Request, Gmail, Sheets, Postgres, Supabase…).
3. Respond to Webhook → `{"ok": true, "summary": "…"}`.
4. Activate it, copy the production path into the chat.

## Patterns

- **Daily brief**: cron workflow → fetch weather/news → Respond; agent triggers `n8n_webhook("brief")`.
- **Lead capture**: agent inserts into Supabase (`supabase_insert`) and calls `n8n_webhook("notify-lead")`.
- **Browser tasks**: n8n can call agent-browser; Agent Studio can also `delegate("agent-browser", …)`.
