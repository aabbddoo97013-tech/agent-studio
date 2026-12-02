# local-ai — skills written for Agent Studio

These nine skills were written for Agent Studio from each project's own documentation (Dec 2026).
They are **not** vendored copies: upstream repos keep their own licenses (see each `SKILL.md`).
Regenerating `skills/index.json` with `scripts/fetch_skills.py` preserves this pack.

| skill | project | license | wired in Agent Studio as |
|---|---|---|---|
| fooocus | lllyasviel/Fooocus (+ mrhan1993/Fooocus-API) | GPL-3.0 | `generate_image(provider="fooocus")` |
| ollama | ollama/ollama | MIT | provider preset «ollama» |
| openvoice | myshell-ai/OpenVoice | MIT | reference (no server; GPU needed) |
| penpot | penpot/penpot | MPL-2.0 | self-host guide + MCP pointer |
| appflowy | AppFlowy-IO/AppFlowy | AGPL-3.0 | file hand-off (Markdown/CSV) |
| n8n | n8n-io/n8n | Sustainable Use License | `n8n_webhook` |
| calcom | calcom/cal.diy | AGPL-3.0 (see repo) | API v2 guide (via n8n bridge) |
| supabase | supabase/supabase | Apache-2.0 | `supabase_query` / `supabase_insert` |
| cline | cline/cline | Apache-2.0 | `delegate("cline" | "cline-plan")` |

ComfyUI (Comfy-Org/ComfyUI, GPL-3.0) from the same list is already integrated (`comfyui_run` tool +
`cli-anything-comfyui` skill), so it has no skill in this pack.
