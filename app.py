#!/usr/bin/env python3
"""
IAFCS content review — tiny web app.

Serves the single-page review tool and persists the reviewer's decisions to a
JSON file on a mounted volume. That means selections survive a different
browser, a different device, a cleared cache, or a lost laptop — the reviewer
can open the same link anywhere and carry on.

Endpoints
  GET  /                 the review tool
  GET  /api/decisions    {"decisions": {...}, "updatedAt": "...", "count": n}
  POST /api/decisions    merge {"decisions": {...}} into storage
  GET  /api/health       liveness

No auth by design: it holds page titles and keep/drop selections, no member PII,
no credentials. If that ever changes, put it behind a token before it is shared.
"""
import json
import os
import secrets
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse

BASE = Path(__file__).resolve().parent
STATIC = BASE / "static"
DATA_DIR = Path(os.environ.get("DATA_DIR", "/data" if Path("/data").is_dir() else BASE / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
STORE = DATA_DIR / "decisions.json"

app = FastAPI(title="IAFCS content review", docs_url=None, redoc_url=None)

# Optional shared-secret gate. Set REVIEW_TOKEN in Railway Variables and share
# the link as https://host/?k=<token> — the token is swapped for an HttpOnly
# cookie so it drops out of the URL bar. Unset = open (fine for localhost).
REVIEW_TOKEN = os.environ.get("REVIEW_TOKEN", "").strip()
COOKIE = "iafcs_review"


@app.middleware("http")
async def gate(request: Request, call_next):
    if not REVIEW_TOKEN:
        return await call_next(request)
    if request.cookies.get(COOKIE) == REVIEW_TOKEN:
        return await call_next(request)
    supplied = request.query_params.get("k", "")
    if supplied and secrets.compare_digest(supplied, REVIEW_TOKEN):
        url = request.url.remove_query_params("k")
        resp = RedirectResponse(str(url), status_code=303)
        resp.set_cookie(COOKIE, REVIEW_TOKEN, httponly=True, samesite="lax",
                        max_age=60 * 60 * 24 * 120)
        return resp
    return JSONResponse({"error": "unauthorised — open the link with ?k=<token>"}, status_code=401)


def load():
    if not STORE.exists():
        return {"decisions": {}, "updatedAt": None}
    try:
        return json.loads(STORE.read_text())
    except Exception:
        return {"decisions": {}, "updatedAt": None}


def save_atomic(payload):
    """Write via temp file + rename so a crash can't truncate the store."""
    fd, tmp = tempfile.mkstemp(dir=str(DATA_DIR), suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(payload, f, indent=1)
        os.replace(tmp, STORE)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


@app.get("/")
def index():
    return FileResponse(str(STATIC / "IAFCS_content_review.html"), media_type="text/html")


@app.get("/api/health")
def health():
    return {"ok": True, "store": str(STORE), "count": len(load()["decisions"])}


@app.get("/api/decisions")
def get_decisions():
    d = load()
    d["count"] = len(d.get("decisions") or {})
    return JSONResponse(d)


@app.post("/api/decisions")
async def post_decisions(request: Request):
    body = await request.json()
    incoming = body.get("decisions") or {}
    if not isinstance(incoming, dict):
        return JSONResponse({"error": "decisions must be an object"}, status_code=400)

    # only accept the three known values, so a malformed client can't poison the store
    clean = {k: v for k, v in incoming.items() if v in ("keep", "drop", "unsure")}
    current = load().get("decisions") or {}

    if body.get("replace"):
        current = clean
    else:
        current.update(clean)

    save_atomic({
        "decisions": current,
        "updatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    })
    return {"ok": True, "count": len(current)}


@app.get("/api/decisions.csv")
def decisions_csv():
    """Plain CSV of everything decided so far — handy for handing back."""
    d = load().get("decisions") or {}
    lines = ["id,decision"]
    for k in sorted(d):
        lines.append(f'"{k}","{d[k]}"')
    from fastapi.responses import PlainTextResponse
    return PlainTextResponse("\n".join(lines) + "\n", media_type="text/csv",
                             headers={"Content-Disposition": 'attachment; filename="iafcs-decisions.csv"'})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
