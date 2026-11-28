[← Studio](../README.md) · [All docs](README.md)

# Running Studio

## Backend (Python 3.12)

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
export STUDIO_DEMO_MODE=1
uvicorn app.main:app --port 8000
```

Add `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` to `.env` for the agents.

## Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

## Demo logins

These exist only with `STUDIO_DEMO_MODE=1`:

- `admin@studio.local` / `admin123`
- `analyst@studio.local` / `analyst123`
- `viewer@studio.local` / `viewer123`

[Full technical reference, including a local Agent Lightning server](reference/running.md)
