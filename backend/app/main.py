"""FastAPI application entry point."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import get_settings
from app.auth.routes import router as auth_router
from app.orders.routes import router as orders_router
from app.dashboard.routes import router as dashboard_router
from app.admin.routes import router as admin_router

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
    version="0.1.0",
)

# CORS — allow all origins in LAN dev environment
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(auth_router)
app.include_router(orders_router)
app.include_router(dashboard_router)
app.include_router(admin_router)


@app.get("/api/health")
async def health():
    """Health-check endpoint."""
    return {"status": "ok", "app": settings.app_name}
