# MarketMate AI — Hackathon Prototype

An affordable, easy-to-use marketing workspace for small businesses. It supports a business profile, product catalogue, content drafting, campaign planning, transparent customer grouping, promotional offer planning, manually entered campaign analytics and evidence-based improvement prompts.

## Requirement coverage

| Brief requirement | Implementation |
|---|---|
| Business profile | Create/update profile, category, location, language, target customer and marketing goal |
| Social captions/promotional content | Gemini API when configured; clearly labelled template fallback otherwise |
| Campaign suggestions | Rule-based suggestions derived from saved business goal, products and target audience |
| Potential customer groups | Rule-based segments from customer purchase count and last purchase date |
| Promotional offers/discounts | Save offers; cautious margin-aware test suggestions using recorded selling price and unit cost |
| Basic performance analytics | Enter campaign report metrics and calculate CTR, conversion rate and ROAS |
| Improvements from campaign results | Transparent heuristic prompts based on entered metrics |

Business requirements are in **docs/BUSINESS_PLAN.md**. Technical limitations and data handling are in **docs/DEMO_AND_LIMITATIONS.md**.

## Stack
- Frontend: React 18, Vite 6, Lucide icons
- Backend: Python, FastAPI, Pydantic, SQLite
- Optional AI: Google Gemini API (server-side key only)

## Windows setup

Requirements: Python 3.10+ (3.12 recommended), Node.js 18+, Git.

### Backend (Terminal 1)

From the project root:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m uvicorn main:app --reload --port 8000
```

If PowerShell blocks activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Check `http://127.0.0.1:8000/api/health` and API docs at `http://127.0.0.1:8000/docs`.

### Frontend (Terminal 2)

From the project root:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`.

### Optional Gemini integration

1. Create a Gemini API key in Google AI Studio.
2. Put it only in `backend/.env` as `GEMINI_API_KEY=...`.
3. Keep `.env` out of Git. Restart the backend.
4. The UI identifies Gemini output separately from template fallback. AI output must be reviewed before publishing.

## Important accuracy notes

- The app does not connect to Instagram, Facebook, WhatsApp or Google Business Profile. Campaign metrics are manually entered by the operator.
- Customer segmentation is a transparent rule-based grouping, not a predictive model. Use consented data; use synthetic data for public demos.
- Offer suggestions are simple heuristics, not profit guarantees. Validate all costs, taxes, terms and local rules.
- No authentication or multi-tenant isolation is included. Run locally for a controlled demo; do not expose publicly with real customer data.
- The competitor comparison is positioning-level, not a verified current pricing/feature audit.

## GitHub safety

`.gitignore` excludes `.env`, virtual environments, SQLite databases and build outputs. Before pushing, run `git status` and confirm secrets/customer data are not staged. Never commit API keys or real customer records.
