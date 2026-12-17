"""FastAPI application factory."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager

from database import init_db
from routes import auth, listings, render, payments, inquiry


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Ridgewood Walkthrough API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(listings.router)
app.include_router(render.router)
app.include_router(payments.router)
app.include_router(inquiry.router)

# Serve uploaded files and rendered videos
import os
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./data/uploads")
RENDER_DIR = os.getenv("RENDER_DIR", "./data/renders")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(RENDER_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")
app.mount("/renders", StaticFiles(directory=RENDER_DIR), name="renders")


@app.get("/health")
def health():
    return {"status": "ok"}
