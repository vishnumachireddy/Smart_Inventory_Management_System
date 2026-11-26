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
import app.models  # Ensure all models are registered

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
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = f"{process_time:.4f}s"
    return response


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
