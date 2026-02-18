"""
Qareen قرين — FastAPI Application
Islamic Ethical Decision AI Backend
"""
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
from loguru import logger
import time

from app.config import settings
from app.database.session import init_db
from app.api.routes import auth, questions, waswasa, admin


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    logger.info(f"🕌 Starting Qareen API [{settings.app_env}]")
    init_db()
    logger.info("✅ Database initialized")
    yield
    logger.info("👋 Shutting down Qareen API")


app = FastAPI(
    title="Qareen API",
    description="""
## Qareen قرين — Islamic Ethical Guidance AI

**Constant Companion Against Waswasa**

This API provides:
- ✅ Instant Hadith-based guidance
- ✅ Halal/Haram decision helper
- ✅ Waswasa counter tool
- ✅ Multi-language support (EN, AR, UR, FR, TR)
- ✅ Scholar verification workflow

### Important Disclaimer
> This API provides **educational guidance** and is **not** a substitute for a qualified Islamic scholar.
> All responses are based on Qur'an and authenticated Hadith collections.
    """,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS ─────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request timing middleware ─────────────────────────────────────────────────
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(round(process_time * 1000, 2))
    return response


# ── Global error handler ──────────────────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled error: {exc}")
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal error occurred. Please try again."},
    )


# ── Routes ────────────────────────────────────────────────────────────────────
API_PREFIX = "/api/v1"

app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(questions.router, prefix=API_PREFIX)
app.include_router(waswasa.router, prefix=API_PREFIX)
app.include_router(admin.router, prefix=API_PREFIX)


# ── Health check ──────────────────────────────────────────────────────────────
@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "app": settings.app_name,
        "version": "1.0.0",
        "env": settings.app_env,
    }


@app.get("/", tags=["Root"])
def root():
    return {
        "message": "بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ",
        "app": "Qareen قرين",
        "tagline": "Constant Companion Against Waswasa",
        "docs": "/docs",
        "version": "1.0.0",
    }
