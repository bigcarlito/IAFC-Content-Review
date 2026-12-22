# IAFCS content review — hosted app

A tiny web app that serves `IAFCS_content_review.html` and **saves the reviewer's
decisions to a JSON file on a Railway volume**. Because the state lives on the
server, Colleen can open the same link on any device, any browser, close her
laptop, clear her cache — and her work is still there.

The same HTML file also works standalone (double-click it) in which case it falls
back to browser storage and shows "Offline mode". One file, two modes.

---

## What's in here

| File | Purpose |
|---|---|
| `app.py` | FastAPI app: serves the page, GET/POST `/api/decisions` |
| `static/IAFCS_content_review.html` | The review tool (823 items) |
| `Dockerfile` | python:3.12-slim + uvicorn |
| `requirements.txt` | fastapi, uvicorn |
| `railway.json` | build/deploy config |

## API

```
GET  /                    the review tool
GET  /api/decisions       {"decisions": {id: "keep"|"drop"|"unsure"}, "count": n, "updatedAt": iso}
POST /api/decisions       merge {"decisions": {...}} into the store
GET  /api/decisions.csv   plain CSV of everything decided so far
GET  /api/health          liveness + store path + count
```

`POST` merges by default (a partial update never wipes the rest) and silently
drops any value that isn't `keep` / `drop` / `unsure`.

---

## Client-directed exclusions

Items the client has ruled out of migration can be hidden from the default list so
the reviewer stops re-reading them. They are **not deleted** — they stay in the
data, stay searchable, and stay decidable via the **"Show excluded"** toggle.

| Group | Count | Reason |
|---|---|---|
| Quick Tips (`childproofingexperts.com`) | 471 | Excluded per Colleen's migration instructions — Quick Tips. |

How it works: `EXCLUDED_IDS` holds the item ids and `EXCLUDE_GROUPS` holds the
reason per group. At load, matching items are stamped with `excludeGroup`, which
`matches()` uses to filter them out unless the toggle is on. Progress and the
"reviewed" count are scoped to non-excluded items, so the bar reflects real
remaining work. Flagging is by id only — no item data is rewritten, and existing
decisions are untouched.

To add a group: extend `EXCLUDE_GROUPS` and append its ids to `EXCLUDED_IDS`.

---

## Deploy to Railway

1. **Get the code into a repo (or upload it).** Either push this folder to a
   GitHub repo and connect it, or run `railway up` from inside this directory
   if you have the Railway CLI.
2. **New service** → deploy from that repo. Railway picks up the `Dockerfile`
   automatically.
3. **Add a volume.** Service → Variables/Settings → **Volumes → Add Volume**,
   mount path **`/data`**. This is the important bit — without it the decisions
   are lost on every redeploy.
4. **Set a shared secret.** Variables → add `REVIEW_TOKEN` = any long random
   string. Without it the app is wide open to anyone with the URL.
5. **Generate a domain.** Settings → Networking → **Generate Domain**.
6. **Open** `https://<your-domain>/?k=<REVIEW_TOKEN>` once. The token is swapped
   for an HttpOnly cookie and dropped from the URL, so the link she bookmarks is
   just `https://<your-domain>/`.

### Verify after deploy

```bash
curl https://<your-domain>/api/health
# {"ok":true,"store":"/data/decisions.json","count":0}

# confirm the gate is on (expect 401)
curl -s -o /dev/null -w '%{http_code}\n' https://<your-domain>/
```

Then open the `?k=` link and check the status line under the header reads
**"Connected — decisions are saved on the server."**

---

## Getting her decisions out

Three ways, all fine:

- **`/api/decisions.csv`** — straight download of every decision. Give this link
  to whoever does the migration.
- **"Export decisions (CSV)"** in the page — richer (includes name, type, folder,
  word count, URL).
- **`data/decisions.json`** on the volume — the raw store.

## Cost

A single small always-on container plus a tiny volume. On Railway's Hobby plan
that is roughly **$1–3/month of usage, usually absorbed by the $5 monthly credit**.
There is no database and no egress to speak of. Scale-to-zero is not configured,
so it bills while running — shut the service down when the review is finished.

## Security notes

- The page contains page titles, extracted text and keep/drop marks. **No member
  email addresses, no passwords.** `users.mdb` is not shipped here and must not be.
- The `REVIEW_TOKEN` gate is a shared secret, not real auth. Good enough for one
  reviewer and a client's internal content list. Do not reuse it elsewhere.
- `noindex` is not set on the HTML — if the URL ever leaks, search engines could
  crawl it. Add a `robots.txt` disallow if that worries you.

## Local run

```bash
pip install -r requirements.txt
DATA_DIR=./data PORT=8080 uvicorn app:app --host 127.0.0.1 --port 8080
# -> http://127.0.0.1:8080
```
