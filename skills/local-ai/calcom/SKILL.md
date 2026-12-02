---
name: calcom
description: Cal.com scheduling infrastructure (open-source Calendly alternative) — self-host or use Cal.com Cloud, create API keys, and book slots / list event types through API v2 (directly or via an n8n webhook). Use when the user mentions Cal.com, booking links, appointment scheduling, or availability APIs.
---

# Cal.com — open scheduling infrastructure

Cal.com (calcom/cal.diy, AGPL-3.0 — see repo for the enterprise directory) is event types,
availability, routing forms, collective rounds and booking management with embeds and a REST
API v2. The repository itself ships an `agents/skills/calcom-api` SKILL.md with references
(auth, bookings, calendars, event types, schedules, slots, webhooks) — reuse it when present.

## Options

- **Cal.com Cloud** (free tier): Settings → Developer → API Keys → create a v2 key (copy the
  `cal_…`/`sk_…` key once). Base URL `https://api.cal.com/v2`.
- **Self-host** (Docker): https://github.com/calcom/cal.diy#self-hosting — requires Postgres.

## API v2 essentials (Bearer key)

```
GET  /event-types                      → list event types & ids
GET  /slots/available?eventTypeId=ID&start=2026-12-03&end=2026-12-04   → free slots
POST /bookings  {"eventTypeId": ID, "start": "2026-12-03T10:00:00Z", "responses": {"name": "…", "email": "…"}}
GET  /bookings?status=upcoming
```

## Integration with Agent Studio

- No native tool yet. Two practical bridges:
  1. Expose an n8n workflow (Webhook → HTTP Request to Cal.com → Respond) and call it with
     `n8n_webhook("book-slot", {"eventTypeId": 123, "start": "…", "name": "…", "email": "…"})`.
  2. Put the Cal.com API key in the environment and let the agent write the exact `curl`/Python
     for the user to run (keys must never be pasted into chat).
- Agent can pre-fill booking data from chat (name, email, preferred time → convert to UTC).
