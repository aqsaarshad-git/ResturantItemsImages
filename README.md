# Restaurant Menu Image Automation

You upload a restaurant menu as a PDF, photo, Word file or text file and get back a visual menu with a picture for every dish.

**Flow:** upload → Gemini (vision) reads the dishes, descriptions and prices → SerpAPI (Google Images) finds 5 candidate photos per dish → Gemini checks which photo really shows the dish → if none passes, GPT Image generates one (at most 10 per day) → images are saved, and the menu is shown.

## Stack

| Part | Tech |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy, PostgreSQL |
| Frontend | React + TypeScript (Vite) |
| Read and check | Gemini (`google-genai`) with structured JSON output |
| Image search | SerpAPI Google Images (Brave also supported) |
| Image generation | OpenAI GPT Image |
| File handling | PyMuPDF (PDF → page images), python-docx, Pillow |

Images are saved under `backend/media/`, so they keep working even if the original website goes offline.

## Run it

**Prerequisite:** PostgreSQL is running and has a database called `menu_images`.

```powershell
# Backend (first time)
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env          # then add your keys; see docs/API_KEYS.md

# Backend (every time)
.venv\Scripts\python -m uvicorn app.main:app --port 8000 --reload
```

```powershell
# Frontend, in a second terminal
cd frontend
npm install
npm run dev                     # open http://localhost:5173
```

The tables are created automatically when the backend first starts.

**Test mode:** any step whose API key is blank uses mock data. The whole flow then runs without keys or cost, and the UI shows a yellow banner.
Sample menus are in `samples/`.

## Settings (`backend/.env`)

| Variable | Default | Meaning |
|---|---|---|
| `GEMINI_READ_MODEL` | `gemini-3.5-flash-lite` | Model that reads the menu (larger Flash models were too slow on the free tier) |
| `GEMINI_FALLBACK_MODEL` | `gemini-3.1-flash-lite` | Used automatically when the main model is overloaded |
| `IMAGE_SEARCH_PROVIDER` | `serpapi` | `serpapi` or `brave` |
| `GEMINI_VERIFY_MODEL` | `gemini-3.5-flash-lite` | Cheaper model that checks candidate photos |
| `OPENAI_IMAGE_MODEL` | `gpt-image-2.5` | Model used for fallback generation |
| `OPENAI_IMAGE_QUALITY` | `medium` | `low` (~$0.006), `medium` (~$0.013) or `high` (~$0.053) per image |
| `MAX_GENERATED_PER_DAY` | `10` | Daily cap on GPT images |
| `VERIFY_MIN_SCORE` | `7` | 0–10; a photo must score at least this to be used |

## API

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/menus` | Upload a menu (multipart field `file`); processing runs in the background |
| `GET` | `/api/menus` | List recent menus |
| `GET` | `/api/menus/{id}` | Menu with its items, statuses and image URLs |
| `POST` | `/api/menus/{id}/retry` | Read the menu again and redo all its images |
| `DELETE` | `/api/menus/{id}` | Delete a menu and its saved images |
| `PATCH` | `/api/items/{id}` | Fix a dish's name, description, price or section |
| `POST` | `/api/items/{id}/retry?mode=search\|generate` | Search again for one dish, or generate its image directly |
| `GET` | `/api/status` | Which providers are live or mock, and today's generation count |

Interactive API docs: http://localhost:8000/docs

## Project layout

```
backend/app/
  main.py               API routes
  models.py             menus, menu_items, generated_images (daily cap)
  services/
    ingest.py           1. validate the upload, convert PDF/photo/DOCX/TXT
    reader.py           2. Gemini reads the menu → structured dishes
    search.py           3. SerpAPI / Brave image search, download candidates
    verify.py           4. Gemini checks the candidates, picks the best
    generate.py         5. GPT Image fallback and daily cap
    pipeline.py         runs 1–6 and saves the results
backend/scripts/check_keys.py   checks keys and model names
frontend/src/           upload page, live progress, visual menu
```
