import os
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.templating import Jinja2Templates

from .core.config import get_settings
from .core.state import StateManager
from .core.om1_client import Om1CameraClient
from .api.routes import router as api_router, init_dependencies

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

settings = get_settings()

# Initialize state and camera client (demo or produktiv based on OM1_DEMO_MODE)
state_manager = StateManager(settings.OM1_CONFIG, settings.OM1_STATE)
camera_client = Om1CameraClient(state_manager)

# Initialize API dependencies
init_dependencies(state_manager, camera_client)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("OM-1 Immich Bridge starting...")
    logger.info(f"Demo mode: {settings.OM1_DEMO_MODE}")
    logger.info(f"Camera client: {type(camera_client._impl).__name__}")
    logger.info(f"Web interface: http://{settings.OM1_WEB_HOST}:{settings.OM1_WEB_PORT}")
    logger.info(f"Allowed roots: {settings.allowed_roots_list}")
    logger.info(f"Staging: {settings.OM1_STAGING}")

    # Ensure directories exist
    for d in [settings.OM1_STAGING, settings.OM1_PHOTO_DIR, settings.OM1_VIDEO_DIR]:
        Path(d).mkdir(parents=True, exist_ok=True)
        logger.info(f"Ensured directory: {d}")

    yield

    # Shutdown
    logger.info("OM-1 Immich Bridge shutting down...")


app = FastAPI(
    title="OM-1 Immich Bridge",
    description="Kamera-Client mit Webinterface für die OM System OM-1 zu Immich",
    version="0.1.0-demo",
    lifespan=lifespan,
)

# API routes
app.include_router(api_router)

# Static files and templates
static_dir = Path(__file__).parent / "static"
templates_dir = Path(__file__).parent / "templates"

if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

templates = Jinja2Templates(directory=str(templates_dir)) if templates_dir.exists() else None


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Serve the web interface."""
    if templates:
        return templates.TemplateResponse("index.html", {"request": request})
    else:
        # Fallback: serve static index.html
        index_path = static_dir / "index.html"
        if index_path.exists():
            return FileResponse(index_path)
        return HTMLResponse("<h1>OM-1 Immich Bridge</h1><p>Webinterface wird geladen...</p>")


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy", "demo_mode": settings.OM1_DEMO_MODE}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.OM1_WEB_HOST,
        port=settings.OM1_WEB_PORT,
        log_level=settings.LOG_LEVEL,
    )
