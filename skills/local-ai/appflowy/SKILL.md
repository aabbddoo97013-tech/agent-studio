---
name: appflowy
description: AppFlowy (open-source AI workspace, Notion alternative, AGPL-3.0) — install the desktop/web app, self-host AppFlowy Cloud, and produce documents/databases the agent writes as Markdown/CSV for import. Use when the user mentions AppFlowy, a Notion alternative, or local-first knowledge bases.
---

# AppFlowy — the AI collaborative workspace that keeps your data

AppFlowy (AppFlowy-IO/AppFlowy, AGPL-3.0) brings projects, wikis, databases (grid/board/calendar)
and team spaces together with built-in AI (local models via Ollama or cloud keys). Data lives on
the user's machine by default; AppFlowy Cloud adds sync/self-hosting.

## Install

- Desktop (macOS / Windows / Linux): https://github.com/AppFlowy-IO/AppFlowy/releases
- Web / self-host: AppFlowy Cloud (Docker) — see `doc` in the repository.

## Using AI features

Settings → AI: choose **Local AI (Ollama)** — picks up models already pulled with `ollama pull` —
or a cloud provider key. The same Ollama instance can power both AppFlowy and Agent Studio.

## How the agent can help

- Write documents with `write_file` as **Markdown** (AppFlowy imports `.md`) and tabular data as
  **CSV** (imported into a grid database).
- Plan a workspace structure (spaces → pages → databases) and generate the import files.
- Summarise meeting notes (`read_url`/`write_file`) into an AppFlowy-ready page.
- AppFlowy stores pages as local SQLite/files; no public REST API for community self-hosts, so
  file hand-off is the integration path (webhooks through n8n for automations).

## Gotchas

- AGPL-3.0: fine for internal use; review obligations before offering it as a hosted service.
- Local AI needs Ollama running (`ollama serve`) and a model with tool support for best results.
