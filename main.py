"""
Main FastAPI application
"""
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config.settings import settings
from src.database.database import create_all_tables

# Configure logging
logging.basicConfig(
    level=settings.LOG_LEVEL,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# Create FastAPI application
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="AI-Powered monitoring and outage prediction system similar to Site24x7"
)

# Initialize database and scheduler on startup
@app.on_event("startup")
async def startup_event():
    logger.info("Starting up AI-Powered Outage Prediction System...")
    try:
        create_all_tables()
        logger.info("Database tables created/verified")
    except Exception as e:
        logger.error(f"Error initializing database: {e}")

    # start background tasks (monitoring, predictions, reports, sync)
    try:
        from src.utils import scheduler
        scheduler.scheduler.start()
        logger.info("Background task scheduler started")
    except Exception as e:
        logger.error(f"Failed to start scheduler: {e}")

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down AI-Powered Outage Prediction System...")
    try:
        from src.utils import scheduler
        scheduler.scheduler.shutdown()
        logger.info("Background task scheduler stopped")
    except Exception as e:
        logger.error(f"Failed to stop scheduler cleanly: {e}")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add cache control middleware for API endpoints
from starlette.middleware.base import BaseHTTPMiddleware
class CacheControlMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        # Disable caching for API endpoints
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response

app.add_middleware(CacheControlMiddleware)

# Mount static files
from fastapi.staticfiles import StaticFiles
try:
    app.mount("/static", StaticFiles(directory="static"), name="static")
except Exception as e:
    logger.warning(f"Could not mount static files: {e}")


# Include routers (with lazy loading)
try:
    from src.api import monitor_routes, prediction_routes, report_routes, rca_routes
    app.include_router(monitor_routes.router)
    app.include_router(prediction_routes.router)
    app.include_router(report_routes.router)
    app.include_router(rca_routes.router)
    logger.info("API routers loaded successfully")
except Exception as e:
    logger.error(f"Error loading routers: {e}")


from fastapi.responses import RedirectResponse

@app.get("/")
async def root():
    """
    Root endpoint - redirect to the dashboard HTML page. Previously returned
    JSON metadata which led to confusion when users hit the base URL and
    expected the UI. A redirect makes the dashboard visible on "/".
    """
    # if someone really needs the JSON they can hit /api/status instead
    return RedirectResponse(url="/dashboard")


@app.get("/dashboard")
async def dashboard():
    """
    Serve the main dashboard HTML
    """
    from fastapi.responses import FileResponse
    return FileResponse("static/index.html", media_type="text/html")


@app.get("/health")
async def health_check():
    """
    Health check endpoint
    """
    # include scheduler status if available
    scheduler_status = None
    try:
        from src.utils import scheduler
        scheduler_status = scheduler.scheduler.scheduler.running
    except Exception:
        scheduler_status = False

    return {
        "status": "healthy",
        "timestamp": __import__('datetime').datetime.utcnow().isoformat(),
        "scheduler_running": scheduler_status
    }


@app.get("/api/status")
async def api_status():
    """
    API status and configuration
    """
    return {
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "debug": settings.DEBUG,
        "endpoints": {
            "monitors": "/api/monitors",
            "predictions": "/api/predictions",
            "reports": "/api/reports"
        }
    }


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """
    Global exception handler
    """
    logger.error(f"Unhandled exception: {str(exc)}")
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"}
    )


if __name__ == "__main__":
    import os
    import uvicorn

    workers = settings.WORKERS
    # Uvicorn multi-worker mode can fail in some Windows environments.
    if settings.DEBUG or os.name == "nt":
        workers = 1

    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        workers=workers,
        reload=settings.DEBUG
    )
