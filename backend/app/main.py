import os
os.environ["SQLALCHEMY_NO_CYTHON"] = "1"

import time
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.core.config import settings
from app.database.connection import engine, get_normalized_database_url
from app.database.base import Base
from app.core.telemetry import setup_query_counter, PerformanceTimingMiddleware
import app.models  # Ensure all models are registered

# Initialize telemetry query listener on the SQLAlchemy engine
setup_query_counter(engine)

# Import API Routers
from app.routers.auth import router as auth_router
from app.routers.users import router as users_router
from app.routers.catalog import router as catalog_router
from app.routers.inventory import router as inventory_router
from app.routers.suppliers import router as suppliers_router
from app.routers.purchases import router as purchases_router
from app.routers.sales import router as sales_router
from app.routers.analytics import router as analytics_router
from app.routers.intelligence import router as intelligence_router
from app.routers.calendar import router as calendar_router
from app.routers.onboarding import router as onboarding_router
from app.routers.staff_lifecycle import router as staff_lifecycle_router
from app.routers.recruitment import router as recruitment_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("stocksense")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing StockSense Database Connection...")
    # Safe table creation check
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database schemas verified.")
    except Exception as e:
        logger.error(f"Error during schema verification: {e}")
    yield
    logger.info("Shutting down StockSense backend.")


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="StockSense – AI-Powered Smart Inventory Management System API",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url=f"{settings.API_V1_STR}/docs",
    redoc_url=f"{settings.API_V1_STR}/redoc",
    lifespan=lifespan
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request duration & SQL query count tracking
app.add_middleware(PerformanceTimingMiddleware)


# Include Routers under API_V1_STR
api_prefix = settings.API_V1_STR
app.include_router(auth_router, prefix=api_prefix)
app.include_router(users_router, prefix=api_prefix)
app.include_router(catalog_router, prefix=api_prefix)
app.include_router(inventory_router, prefix=api_prefix)
app.include_router(suppliers_router, prefix=api_prefix)
app.include_router(purchases_router, prefix=api_prefix)
app.include_router(sales_router, prefix=api_prefix)
app.include_router(analytics_router, prefix=api_prefix)
app.include_router(intelligence_router, prefix=api_prefix)
app.include_router(calendar_router, prefix=api_prefix)
app.include_router(onboarding_router, prefix=api_prefix)
app.include_router(staff_lifecycle_router, prefix=api_prefix)
app.include_router(recruitment_router, prefix=api_prefix)


@app.get("/health", tags=["Health Check"])
def health_check():
    db_status = "connected"
    try:
        with engine.connect() as conn:
            pass
    except Exception as e:
        db_status = f"error: {str(e)}"

    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "database": db_status
    }


@app.get("/", tags=["Root"])
def root():
    return {
        "message": f"Welcome to {settings.APP_NAME} API. Visit {settings.API_V1_STR}/docs for API documentation.",
        "version": "1.0.0"
    }
