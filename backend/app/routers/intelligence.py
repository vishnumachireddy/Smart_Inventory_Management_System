from typing import List
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.core.permissions import get_current_user, get_current_store, require_any_role, require_manager_or_admin
from app.models.auth import User, Store
from app.schemas.intelligence import (
    DemandForecastResponse,
    ReorderRecommendationResponse,
    InventoryIntelligenceResponse,
    AssistantQueryRequest,
    AssistantQueryResponse,
)
from app.ml.forecasting import DemandForecastingEngine
from app.ml.recommendations import InventoryOptimizationEngine
from app.ml.assistant import AIAssistantEngine

router = APIRouter(prefix="/ai", tags=["AI & Machine Learning Engine"])


@router.get("/forecast/{product_id}", response_model=DemandForecastResponse)
def get_product_forecast(
    product_id: int,
    horizon: int = Query(7, ge=1, le=30),
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    try:
        forecast = DemandForecastingEngine.forecast_demand(
            db, store_id=store.id, product_id=product_id, horizon_days=horizon
        )
        return forecast
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/reorder-recommendations", response_model=List[ReorderRecommendationResponse])
def get_reorder_recommendations(
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    return InventoryOptimizationEngine.get_reorder_recommendations(db, store)


@router.get("/inventory-intelligence", response_model=InventoryIntelligenceResponse)
def get_inventory_intelligence(
    store: Store = Depends(get_current_store),
    db: Session = Depends(get_db)
):
    return InventoryOptimizationEngine.get_inventory_intelligence(db, store)


@router.post("/assistant/chat", response_model=AssistantQueryResponse)
def query_assistant(
    req: AssistantQueryRequest,
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_any_role),
    db: Session = Depends(get_db)
):
    return AIAssistantEngine.answer_query(db, store, req.question)
