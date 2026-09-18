"""FastAPI application entry point."""
import asyncio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import get_settings
from app.auth.routes import router as auth_router
from app.orders.routes import router as orders_router
from app.dashboard.routes import router as dashboard_router
from app.admin.routes import router as admin_router
from app.erp.routes import router as erp_router
from app.db.session import async_session
from app.orders import service as order_service
from app.dashboard.retention import initialize_recent_activity, run_cleanup_loop
from app.erp.sync_scheduler import run_erp_sync_loop
from app.workflow.reminder_service import run_stage_sla_reminder_loop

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
app.include_router(erp_router)

activity_cleanup_task: asyncio.Task | None = None
stage_sla_reminder_task: asyncio.Task | None = None
erp_sync_task: asyncio.Task | None = None


@app.on_event("startup")
async def repair_orphan_approval_states():
    """Repair pending orders created before approval-state initialization existed."""
    async with async_session() as db:
        await order_service.clear_stale_inquiry_material_approval_levels(db)
        await order_service.reconcile_all_orphan_orders(db)
        await order_service.backfill_approval_history(db)
        await initialize_recent_activity(db)
        await db.commit()
    global activity_cleanup_task, stage_sla_reminder_task, erp_sync_task
    activity_cleanup_task = asyncio.create_task(run_cleanup_loop())
    stage_sla_reminder_task = asyncio.create_task(run_stage_sla_reminder_loop())
    if settings.erp_enabled:
        erp_sync_task = asyncio.create_task(run_erp_sync_loop())


@app.on_event("shutdown")
async def stop_dashboard_activity_cleanup():
    tasks = [task for task in (activity_cleanup_task, stage_sla_reminder_task, erp_sync_task) if task is not None]
    for task in tasks:
        task.cancel()
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)


@app.get("/api/health")
async def health():
    """Health-check endpoint."""
    return {"status": "ok", "app": settings.app_name}
