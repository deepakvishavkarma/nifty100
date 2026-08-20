"""FastAPI server entry point (Sprint 6, Day 38).

Run with: uvicorn src.api.main:app --port 8000
Docs at: http://localhost:8000/docs
"""

from __future__ import annotations

import logging
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

ROOT = Path(__file__).resolve().parent.parent.parent
DB_PATH = ROOT / "data" / "nifty100.db"

logger = logging.getLogger("nifty100.api")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

START_TIME = time.time()
API_VERSION = "1.0.0"

ALL_TABLES = [
    "companies",
    "profitandloss",
    "balancesheet",
    "cashflow",
    "analysis",
    "documents",
    "prosandcons",
    "sectors",
    "stock_prices",
    "market_cap",
    "financial_ratios",
    "peer_groups",
]


@contextmanager
def get_db():
    """SQLite connection function - yields a connection, always closes it."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


app = FastAPI(
    title="Nifty 100 Financial Intelligence Platform API",
    description="REST API for the Nifty 100 analytics platform, built across Sprints 1-6.",
    version=API_VERSION,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # internal use only
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    elapsed_ms = (time.time() - start) * 1000
    logger.info(
        f"{request.method} {request.url.path} -> {response.status_code} ({elapsed_ms:.1f}ms)"
    )
    return response


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """The spec calls for HTTP 400 on invalid query parameter values; FastAPI's
    default for a type-validation failure is 422, so remap it here."""
    return JSONResponse(status_code=400, content={"detail": exc.errors()})


from src.api.routers import (
    companies,
    documents,
    health,
    peers,
    portfolio,
    screener,
    sectors,
    valuation,
)

app.include_router(health.router, prefix="/api/v1")
app.include_router(companies.router, prefix="/api/v1")
app.include_router(screener.router, prefix="/api/v1")
app.include_router(sectors.router, prefix="/api/v1")
app.include_router(peers.router, prefix="/api/v1")
app.include_router(valuation.router, prefix="/api/v1")
app.include_router(portfolio.router, prefix="/api/v1")
app.include_router(documents.router, prefix="/api/v1")


@app.get("/")
def root():
    """Redirect info: points users to the interactive API docs."""
    return {"message": "Nifty 100 Financial Intelligence Platform API", "docs": "/docs"}
