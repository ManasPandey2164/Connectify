import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

PROCESS_START_TIME = datetime.now(timezone.utc)
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.core.exceptions import AppError
from app.api.v1.auth import router as auth_v1_router
from app.api.v1.users import router as users_v1_router
from app.api.v1.connections import router as connections_v1_router
from app.api.v1.admin import router as admin_v1_router
from app.api.v1.chat import router as chat_v1_router
from app.api.legacy import router as legacy_router
from app.websocket.signaling import router as ws_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup actions
    yield
    # Shutdown actions


app = FastAPI(
    title="Connectify API",
    description="Full-stack WebRTC Video Calling Application with FastAPI and PostgreSQL",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS Middleware
origins = settings.CORS_ORIGINS
if isinstance(origins, str):
    origins = [o.strip() for o in origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Exception Handlers
@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"message": exc.message, "success": False},
    )


@app.exception_handler(Exception)
async def generic_error_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"message": "An unexpected error occurred", "success": False},
    )


# Health Check (matches original Express /health)
@app.get("/health", response_class=PlainTextResponse)
async def health_check():
    return "Server is running"


# API Routers
app.include_router(auth_v1_router, prefix="/api/v1")
app.include_router(users_v1_router, prefix="/api/v1")
app.include_router(connections_v1_router, prefix="/api/v1")
app.include_router(admin_v1_router, prefix="/api/v1")
app.include_router(chat_v1_router, prefix="/api/v1")
app.include_router(legacy_router, prefix="/api")

# WebSocket Router
app.include_router(ws_router)

# Static Files (Production Frontend Serving)
frontend_dist = Path(__file__).resolve().parent.parent.parent / "connectify" / "dist"
if frontend_dist.exists() and (frontend_dist / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=str(frontend_dist / "assets")), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        # Allow API routes, docs, and health check to pass through
        file_path = frontend_dist / full_path
        if file_path.is_file():
            return FileResponse(str(file_path))
        return FileResponse(str(frontend_dist / "index.html"))
