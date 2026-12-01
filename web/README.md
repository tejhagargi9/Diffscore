# Diffscore web

The landing page (`/`) and the app screens (`/runs`, `/runs/[id]`, `/diff`), built
with Next.js 15, Tailwind v4 and shadcn/ui. The app screens read the Diffscore API
(`src/diffscore/api.py`) with TanStack Query and poll while a run is in flight.

## Run it

The API must be running first (from the repo root):

```bash
docker compose --profile app up -d     # postgres, redis, API on :8000, queue worker
```

Then:

```bash
npm install
npm run dev                            # http://localhost:3000, app at /runs
```

| Variable | Default | What it is |
| --- | --- | --- |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Where the browser reaches the API. Set to `https://api.diffscore.space` in production. |

The API's `CORS_ORIGINS` must include this site's origin.

## Screens

| Route | Shows |
| --- | --- |
| `/runs` | Sample suites to run, each suite with its judge's trust status, recent runs with live progress |
| `/runs/[id]` | The verdict against the baseline, tiles, the judge trust card, every case with input, output and grades (judge criteria and evidence quote) |
| `/diff?baseline=&candidate=` | The verdict with its p-value first, then only the cases that changed |

Visitors see public projects (samples and the playground). Pasting the API's
`API_KEY` under "Owner access" on `/runs` shows private projects too; the key is
kept in that browser's localStorage only.

## Checks

```bash
npx tsc --noEmit && npm run lint && npm run build
```
