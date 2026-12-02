from typing import Optional, List, Dict, Any
from datetime import date, datetime
from pydantic import BaseModel, Field, ConfigDict
from app.models.intelligence import NotificationType, NotificationPriority


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    store_id: int
    type: NotificationType
    priority: NotificationPriority
    title: str
    message: str
    reference_type: Optional[str] = None
    reference_id: Optional[str] = None
    is_read: bool
    read_at: Optional[datetime] = None
    created_at: datetime


class ForecastPoint(BaseModel):
    date: str
    predicted_quantity: float
    lower_bound: float
    upper_bound: float


class DemandForecastResponse(BaseModel):
    product_id: int
    product_name: str
    category_name: str
    horizon_days: int
    total_predicted_demand: float
    daily_average_demand: float
    confidence_score: float
    algorithm_name: str
    evaluation_metrics: Dict[str, float]  # MAE, RMSE, WAPE
    forecast_points: List[ForecastPoint]
    historical_sales_points: List[Dict[str, Any]] = []


class ReorderRecommendationResponse(BaseModel):
    product_id: int
    product_name: str
    sku: str
    category_name: str
    current_stock: int
    reserved_stock: int
    available_stock: int
    incoming_po_stock: int
    lead_time_days: int
    average_daily_demand: float
    lead_time_demand: float
    safety_stock: float
    reorder_point: float
    recommended_quantity: int
    urgency: str  # Critical, High, Normal, Overstocked
    expected_stockout_days: Optional[int] = None
    supplier_id: Optional[int] = None
    supplier_name: Optional[str] = None
    estimated_cost: float
    explanation: str


class InventoryIntelligenceItem(BaseModel):
    product_id: int
    product_name: str
    category_name: str
    sku: str
    velocity_classification: str  # Fast-Moving, Slow-Moving, Non-Moving, Dead Stock
    stock_turnover_ratio: float
    days_of_supply: float
    sales_velocity_daily: float
    total_quantity_sold_30d: int
    current_stock: int
    status_recommendation: str


class InventoryIntelligenceResponse(BaseModel):
    fast_moving: List[InventoryIntelligenceItem]
    slow_moving: List[InventoryIntelligenceItem]
    non_moving: List[InventoryIntelligenceItem]
    dead_stock: List[InventoryIntelligenceItem]
    overstocked: List[InventoryIntelligenceItem]


class AssistantQueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    conversation_id: Optional[int] = None
    target_store_id: Optional[int] = None


class AssistantQueryResponse(BaseModel):
    conversation_id: Optional[int] = None
    question: str
    answer: str
    intent: str
    blocked: bool = False
    data_summary: Optional[Dict[str, Any]] = None
    tables: List[Dict[str, Any]] = []
    charts: List[Dict[str, Any]] = []
    sources: List[Dict[str, Any]] = []
    source_timestamp: Optional[str] = None
    provider_meta: Optional[Dict[str, Any]] = None
    proposed_action: Optional[Dict[str, Any]] = None
    recommendations: Optional[List[str]] = None
    suggested_actions: Optional[List[Dict[str, str]]] = None


class AIConversationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    role_scope: str
    store_id: Optional[int] = None
    last_message_at: datetime
    created_at: datetime


class AIMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sender: str
    content: str
    intent: Optional[str] = None
    structured_payload: Optional[Dict[str, Any]] = None
    created_at: datetime


class AIConversationDetailResponse(AIConversationSummary):
    messages: List[AIMessageResponse] = []
