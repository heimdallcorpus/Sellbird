# Ridgewood — Real Estate Walkthrough Platform

Turn listing photos into walkthrough videos worth sending. Free preview. Paid master. No filming crew.

Rebuilt from the ground up with a real backend: user accounts, photo storage, ffmpeg render jobs, test-mode payments, and download access control.

## Project layout

```
realestate-walkthrough/
├── backend/              # FastAPI + SQLite API
│   ├── main.py           # App factory, CORS, static mounts
│   ├── database.py       # SQLite schema + connection
│   ├── auth.py           # JWT issue/verify + bcrypt
│   ├── models.py         # Pydantic request/response schemas
│   ├── services/video.py # ffmpeg walkthrough assembly
│   ├── routes/
│   │   ├── auth.py       # register / login / me
│   │   ├── listings.py   # CRUD + photo upload
│   │   ├── render.py     # render jobs + status + download
│   │   ├── payments.py   # test-mode payment
│   │   └── inquiry.py    # contact form
│   └── requirements.txt
├── frontend/             # Exact UI (unchanged design), API-connected
│   ├── index.html
│   ├── styles/main.css   # same CSS as the approved UI
│   └── scripts/app.js    # fetch() to /api endpoints
├── .env.example
├── Procfile
└── README.md
```

## Features

- **Auth:** register / login / JWT bearer, protected routes
- **Listings:** create a listing, set name/purpose/style/music
- **Photos:** drag & drop or choose files (max 10), delete, gallery
- **Zillow import:** paste a listing URL (demo pulls sample photos)
- **Render:** ffmpeg assembles photos into a 720p walkthrough with slow zoom + listing text overlay
- **Free tier:** one preview per user, watermarked
- **Master tier:** ₦10,000 test-mode payment unlocks unwatermarked 1080p + download
- **Download:** gated behind completed render + paid tier
- **Inquiry:** contact form → stored in DB
- **Deploy:** frontend to Vercel (static), backend to any host (Render / Railway / fly.io / VPS)

## Run locally

```bash
# 1. Copy env and edit secrets
cp .env.example .env
# edit .env: set SECRET_KEY, DATABASE_URL, BASE_URL

# 2. Install deps
cd backend
pip install -r requirements.txt

# 3. Start the API
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# 4. Open the frontend
# Serve frontend/index.html on any static host, or open directly.
# Point the app at your API: set window.__RIDGEWOOD_API_BASE in browser console
# before loading, or edit scripts/app.js API_BASE default.

# Example: open frontend with python
cd ../frontend
python3 -m http.server 5173
# open http://localhost:5173
```

In browser console (before the page loads, or set via `.env` → `BASE_URL` then redeploy):
```js
window.__RIDGEWOOD_API_BASE = 'http://localhost:8000';
```

## API endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | /auth/register | No | Create account |
| POST | /auth/login | No | Get JWT token |
| GET | /auth/me | Yes | Current user |
| POST | /listings | Yes | Create listing |
| GET | /listings | Yes | List user's listings |
| POST | /listings/{id}/photos | Yes | Upload photos (multipart) |
| GET | /listings/{id}/photos | Yes | List photos |
| DELETE | /listings/photos/{id} | Yes | Delete photo |
| POST | /render | Yes | Start render job |
| GET | /render/{id} | Yes | Render status |
| GET | /render/{id}/download | Yes | Download mp4 (done only) |
| POST | /payments | Yes | Test-mode payment |
| POST | /inquiry | No | Contact form |

## Deploy

**Frontend (Vercel):** drag the `frontend/` folder into Vercel, or connect the git repo. It's static HTML/CSS/JS.

**Backend:** deploy `backend/` to a Python host. Set env vars from `.env.example`. The API serves uploaded files at `/uploads/*` and rendered videos at `/renders/*`.

**CORS:** `main.py` allows all origins (`*`). Lock this down to your Vercel domain in production.

## Notes

- Video renders in the backend via ffmpeg (libx264, 720p, 30fps, ~2.5s per photo with slow zoom).
- Payments are **test mode only**. Wire a real provider (Paystack/Stripe/Flutterwave) behind a verified webhook before charging real money.
- Render jobs run in background tasks. For production scale, replace the in-memory job tracker with Redis + a worker queue.
