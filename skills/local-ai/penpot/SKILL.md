---
name: penpot
description: Self-host Penpot (open-source design platform, Figma alternative, MPL-2.0) with Docker and use it from the agent's workflow — exporting SVG/design specs, linking Penpot MCP, or handing generated UI assets to a team. Use when the user mentions Penpot, open-source design tools, or self-hosting a Figma alternative.
---

# Penpot — open-source design platform

Penpot (penpot/penpot, MPL-2.0) is a web design & prototyping tool for product teams:
Figma/FigJam-style canvas, flex/grid layouts, SVG-native files, real-time collaboration and a
plugin API. It is actively developed (commits daily) and ships a **Penpot MCP** server image
for AI agents.

## Self-host (Docker Compose)

```bash
curl -o docker-compose.yaml https://raw.githubusercontent.com/penpot/penpot/main/docker/images/docker-compose.yaml
docker compose -p penpot up -d
# open http://localhost:9001 — first user sign-up becomes the admin
```

Requirements: Docker 25+, 4 GB RAM. Configuration via `PENPOT_FLAGS` (SMTP, OAuth, S3 assets…).

## How the agent can help

- **Design work**: load `frontend-design` / `impeccable` / `hallmark` skills, write the UI as
  HTML/CSS or SVG, then the user imports the SVG into Penpot (Penpot is SVG-native).
- **Review**: the agent can read exported SVG/JSON (`read_file`) and audit spacing, contrast, tokens.
- **Penpot MCP**: the repository contains an MCP server image; point an MCP-capable client at it
  to create/modify files from prompts. Agent Studio does not embed an MCP client — use the
  «custom» preset / `n8n_webhook` to bridge workflows if needed.
- **Automation**: Penpot webhooks/plugins can call an n8n workflow; trigger the reverse with
  `n8n_webhook`.

## Gotchas

- The hosted penpot.app is free too — self-hosting matters for data control/offline.
- Files are stored in Postgres + S3-compatible storage; back both up.
- Fonts are stored per-file; self-hosted instances need a fonts directory for local fonts.
