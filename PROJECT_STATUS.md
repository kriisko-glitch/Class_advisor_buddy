# Project Status (BMCC Advisor MVP)

Last updated: 2026-02-28

## MVP Summary
This MVP provides a local API that exposes BMCC live schedule data and BMCC catalog requirements. A hosted GPT uses Actions to call this API and build advisor-style plans:
- Published terms: schedule-verified courses only.
- Unpublished terms: projected plans clearly labeled (no availability claims).

## Current Architecture
- Local API (FastAPI): `bmcc_schedule_api/app.py`
  - Schedule endpoints: `/terms`, `/schedule/{term_id}`
  - Catalog endpoints: `/catalog/aaot`, `/catalog/asot-cs`, `/catalog/ast-business`, `/catalog/program/{poid}`
- Public tunnel: Cloudflare Tunnel (quick URL, changes on restart)
- GPT Builder:
  - System prompt: `bmcc_schedule_api/agent_system_prompt.txt`
  - Actions spec: `bmcc_schedule_api/openapi.json` (server URL must match the current tunnel URL)

## How to Run (Local)
1) Start the API:

```
cd D:\Class_advisor_buddy\bmcc_schedule_api
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\uvicorn app:app --host 0.0.0.0 --port 8000
```

2) Start a tunnel (optional for hosted GPT Actions):

```
cloudflared tunnel --url http://localhost:8000
```

3) Update `openapi.json` with the new tunnel URL and re-upload to the GPT Action if needed.

## Known Constraints
- BMCC schedule only publishes upcoming terms. Future terms must be labeled as projected.
- Catalog access can be blocked in hosted browsing; the API fetches catalog pages directly to avoid that.
- The tunnel URL changes on restart; GPT Action must be updated.

## Advisor Use Pattern
- Ask for program + start term + credit load + completed courses + modality + transfer target.
- For "next available Fall/Spring": if only a past term is published, ask whether to use it as a template or project the next unpublished term.

## Next Work: Transfer School Requirements
Main requested feature: align BMCC courses to transfer-school degree requirements (EOU, etc.).

Recommended approach:
1) Create school-specific requirement endpoints (example):
   - `/transfer/eou/major/{major}`
   - `/transfer/psu/major/{major}`
   - Each endpoint should scrape the school?s official degree requirements page and return clean text + source URL.

2) Add a mapping layer:
   - Maintain a mapping file (e.g., `transfer_maps.json`) that links BMCC courses to transfer-school equivalents.
   - Use Oregon transfer tools (OTM, Core Transfer Maps) as a baseline where applicable.

3) Planning logic:
   - Build a requirement checklist from the transfer-school requirements.
   - Recommend BMCC courses that satisfy those requirements first, then fill AAOT/ASOT requirements.
   - Clearly flag any ambiguous equivalencies for advisor verification.

4) Validation:
   - Add prompts/tests for common targets (EOU, OSU, PSU) and confirm tool outputs.

## Files to Keep
- `bmcc_schedule_api/app.py`
- `bmcc_schedule_api/requirements.txt`
- `bmcc_schedule_api/openapi.json`
- `bmcc_schedule_api/agent_system_prompt.txt`
- `bmcc_schedule_api/README.md`

## Files Removed as Legacy
- Old Codex skill assets (`skills/`)
- `bmcc_schedule_api/aaot_requirements.md` (replaced by live catalog endpoint)
- `bmcc_schedule_api/openapi.yaml` (replaced by JSON spec)
