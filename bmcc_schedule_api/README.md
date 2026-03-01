# BMCC Schedule + Catalog API (Local)

This service fetches BMCC live schedule data and BMCC catalog requirements and exposes them as JSON for a hosted advisor agent.

## Run
1) Create a venv and install deps:

```
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
```

2) Start the API:

```
.\.venv\Scripts\uvicorn app:app --host 0.0.0.0 --port 8000
```

## Endpoints
- `GET /health`
- `GET /terms`
- `GET /schedule/{term_id}?delivery=Online,Hybrid&q=WR&limit=25`
- `GET /catalog/aaot`
- `GET /catalog/asot-cs`
- `GET /catalog/ast-business`
- `GET /catalog/program/{poid}`

## OpenAPI for GPT Actions
Use `openapi.json` in the GPT builder. Update the server URL to the current tunnel URL.

## Tunnel (optional)
Expose locally with Cloudflare Tunnel:

```
cloudflared tunnel --url http://localhost:8000
```

## Notes
- Published terms only include the current schedule window. Future terms should be marked as projected.
- The schedule delivery filter accepts values like `Online,Hybrid` and also `Online or Hybrid`.

## Advisor Feedback (MVP)
- Primary need: align BMCC plans to transfer-school degree requirements (e.g., EOU).
- Requirement data should be pulled live from the destination school's official pages.

## Roadmap: Transfer School Alignment
1) Add transfer-school endpoints to `app.py` that fetch and return clean requirement text.
2) Maintain a mapping layer that links BMCC courses to transfer-school equivalents.
3) Update the agent prompt to build plans that satisfy transfer requirements first, then AAOT/ASOT.
