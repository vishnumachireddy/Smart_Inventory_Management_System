import asyncio
import json
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, HTTPException, Header
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.core.permissions import (
    get_current_user,
    get_current_store,
    require_manager,
    RoleChecker,
)
from app.models.auth import User, Store, UserRole
from app.models.intelligence import AIConversation, AIMessage
from app.schemas.intelligence import (
    DemandForecastResponse,
    ReorderRecommendationResponse,
    InventoryIntelligenceResponse,
    AssistantQueryRequest,
    AssistantQueryResponse,
    AIConversationSummary,
    AIConversationDetailResponse,
)
from app.ml.forecasting import DemandForecastingEngine
from app.ml.recommendations import InventoryOptimizationEngine
from app.ml.assistant import AIAssistantEngine
from app.ml.llm_provider import get_provider_status
from app.ml.copilot_tools import (
    tool_daily_briefing,
    tool_inventory_intelligence,
    tool_platform_intelligence,
)

router = APIRouter(prefix="/ai", tags=["AI & Machine Learning Engine"])

require_copilot_user = RoleChecker([UserRole.PLATFORM_ADMIN, UserRole.MANAGER, UserRole.STAFF])


def _get_copilot_store(
    x_store_id: Optional[str] = Header(None, alias="X-Store-Id"),
    current_user: User = Depends(require_copilot_user),
    db: Session = Depends(get_db),
) -> Optional[Store]:
    if current_user.role == UserRole.PLATFORM_ADMIN:
        return None
    return get_current_store(x_store_id=x_store_id, current_user=current_user, db=db)


# =============================================================================
# EXISTING ML FORECASTING & INVENTORY OPTIMIZATION ENDPOINTS (PRESERVED)
# =============================================================================

@router.get("/forecast/{product_id}", response_model=DemandForecastResponse)
def get_product_forecast(
    product_id: int,
    horizon: int = Query(7, ge=1, le=30),
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    try:
        return DemandForecastingEngine.forecast_demand(
            db, store_id=store.id, product_id=product_id, horizon_days=horizon
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/reorder-recommendations", response_model=List[ReorderRecommendationResponse])
def get_reorder_recommendations(
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    cache_key = f"ai:reorder:{store.id}"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    data = InventoryOptimizationEngine.get_reorder_recommendations(db, store)
    backend_cache.set(cache_key, data, ttl=60.0, store_id=store.id)
    return data


@router.get("/inventory-intelligence", response_model=InventoryIntelligenceResponse)
def get_inventory_intelligence(
    store: Store = Depends(get_current_store),
    current_user: User = Depends(require_manager),
    db: Session = Depends(get_db)
):
    from app.core.cache import backend_cache
    cache_key = f"ai:intelligence:{store.id}"
    cached = backend_cache.get(cache_key)
    if cached is not None:
        return cached

    data = InventoryOptimizationEngine.get_inventory_intelligence(db, store)
    backend_cache.set(cache_key, data, ttl=60.0, store_id=store.id)
    return data


# =============================================================================
# UPGRADED AI INVENTORY COPILOT ENDPOINTS (THREE-ROLE RBAC)
# =============================================================================

@router.get("/assistant/config")
def get_assistant_config(
    store: Optional[Store] = Depends(_get_copilot_store),
    current_user: User = Depends(require_copilot_user),
    db: Session = Depends(get_db),
):
    role = current_user.role
    if role == UserRole.PLATFORM_ADMIN:
        prompts = [
            "Give me a global store health comparison across all registered stores",
            "What is the status of pending store onboarding applications?",
            "Show store comparison chart and top operational risks",
            "Generate a platform store health summary report",
        ]
        stores_list = [
            {"id": s.id, "name": s.name, "code": s.code, "is_active": s.is_active}
            for s in db.query(Store).order_by(Store.id.asc()).all()
        ]
    elif role == UserRole.MANAGER:
        prompts = [
            "Give me today's Daily AI Operations Briefing",
            "Which products are low or out of stock, and what is excess inventory?",
            "Show batches expiring in 7, 15, and 30 days with at-risk cost value",
            "Forecast 7-day demand and projected stockout risk",
            "What should I reorder today without duplicating pending POs?",
            "Analyze weekly & monthly sales trends, margins, and slow movers",
            "Show pending purchase orders and supplier delivery performance",
        ]
        stores_list = [{"id": store.id, "name": store.name, "code": store.code, "is_active": store.is_active}] if store else []
    else:
        prompts = [
            "Which products are low or out of stock right now?",
            "Show batches expiring within 7, 15, and 30 days with FEFO actions",
            "Show today's sales and top-selling items",
            "Are there any unusual stock movements recently?",
        ]
        stores_list = [{"id": store.id, "name": store.name, "code": store.code, "is_active": store.is_active}] if store else []

    return {
        "role": role.value,
        "store": {"id": store.id, "name": store.name, "code": store.code} if store else None,
        "available_stores": stores_list,
        "provider": get_provider_status(),
        "suggested_questions": prompts,
        "supports_streaming": True,
        "can_propose_store_actions": role == UserRole.MANAGER,
    }


@router.get("/assistant/briefing")
def get_assistant_briefing(
    target_store_id: Optional[int] = Query(None),
    store: Optional[Store] = Depends(_get_copilot_store),
    current_user: User = Depends(require_copilot_user),
    db: Session = Depends(get_db),
):
    role = current_user.role
    if role == UserRole.PLATFORM_ADMIN:
        return {"role": role.value, "briefing": tool_platform_intelligence(db, target_store_id=target_store_id)}
    if role == UserRole.MANAGER:
        return {"role": role.value, "briefing": tool_daily_briefing(db, store)}
    # Staff receives strictly operational inventory briefing (no financial/valuation cost data)
    return {"role": role.value, "briefing": tool_inventory_intelligence(db, store, include_financials=False, limit=6)}


@router.get("/assistant/conversations", response_model=List[AIConversationSummary])
def list_conversations(
    store: Optional[Store] = Depends(_get_copilot_store),
    current_user: User = Depends(require_copilot_user),
    db: Session = Depends(get_db),
):
    query = db.query(AIConversation).filter(
        AIConversation.user_id == current_user.id,
        AIConversation.role_scope == current_user.role.value,
    )
    if current_user.role != UserRole.PLATFORM_ADMIN and store:
        query = query.filter(AIConversation.store_id == store.id)
    return query.order_by(AIConversation.last_message_at.desc(), AIConversation.id.desc()).limit(30).all()


@router.get("/assistant/conversations/{conversation_id}", response_model=AIConversationDetailResponse)
def get_conversation_detail(
    conversation_id: int,
    store: Optional[Store] = Depends(_get_copilot_store),
    current_user: User = Depends(require_copilot_user),
    db: Session = Depends(get_db),
):
    conv = db.query(AIConversation).filter(
        AIConversation.id == conversation_id,
        AIConversation.user_id == current_user.id,
        AIConversation.role_scope == current_user.role.value,
    ).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    if current_user.role != UserRole.PLATFORM_ADMIN and store and conv.store_id != store.id:
        raise HTTPException(status_code=403, detail="Unauthorized conversation access.")
    return conv


@router.delete("/assistant/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    store: Optional[Store] = Depends(_get_copilot_store),
    current_user: User = Depends(require_copilot_user),
    db: Session = Depends(get_db),
):
    conv = db.query(AIConversation).filter(
        AIConversation.id == conversation_id,
        AIConversation.user_id == current_user.id,
        AIConversation.role_scope == current_user.role.value,
    ).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    if current_user.role != UserRole.PLATFORM_ADMIN and store and conv.store_id != store.id:
        raise HTTPException(status_code=403, detail="Unauthorized conversation access.")
    db.delete(conv)
    db.commit()
    return {"message": "Conversation deleted.", "id": conversation_id}


@router.delete("/assistant/conversations")
def clear_all_conversations(
    store: Optional[Store] = Depends(_get_copilot_store),
    current_user: User = Depends(require_copilot_user),
    db: Session = Depends(get_db),
):
    query = db.query(AIConversation).filter(
        AIConversation.user_id == current_user.id,
        AIConversation.role_scope == current_user.role.value,
    )
    if current_user.role != UserRole.PLATFORM_ADMIN and store:
        query = query.filter(AIConversation.store_id == store.id)
    convs = query.all()
    for c in convs:
        db.delete(c)
    db.commit()
    return {"message": f"Cleared {len(convs)} conversation(s)."}


@router.post("/assistant/chat", response_model=AssistantQueryResponse)
async def query_assistant(
    req: AssistantQueryRequest,
    store: Optional[Store] = Depends(_get_copilot_store),
    current_user: User = Depends(require_copilot_user),
    db: Session = Depends(get_db),
):
    target_store_id = req.target_store_id if current_user.role == UserRole.PLATFORM_ADMIN else None
    return await AIAssistantEngine.run_copilot_turn(
        db=db,
        user=current_user,
        question=req.question,
        assigned_store=store,
        conversation_id=req.conversation_id,
        target_store_id=target_store_id,
    )


@router.post("/assistant/stream")
async def stream_assistant(
    req: AssistantQueryRequest,
    store: Optional[Store] = Depends(_get_copilot_store),
    current_user: User = Depends(require_copilot_user),
    db: Session = Depends(get_db),
):
    """
    Streams grounded AI Copilot response as Server-Sent Events (SSE):
    1. 'meta' event with tables, charts, citations, provider_meta, proposed_action
    2. 'chunk' events streaming answer text cleanly
    3. 'done' event completing transmission
    """
    target_store_id = req.target_store_id if current_user.role == UserRole.PLATFORM_ADMIN else None
    result = await AIAssistantEngine.run_copilot_turn(
        db=db,
        user=current_user,
        question=req.question,
        assigned_store=store,
        conversation_id=req.conversation_id,
        target_store_id=target_store_id,
    )

    async def event_generator():
        meta_payload = {
            "conversation_id": result.get("conversation_id"),
            "question": result.get("question"),
            "intent": result.get("intent"),
            "blocked": result.get("blocked", False),
            "data_summary": result.get("data_summary"),
            "tables": result.get("tables", []),
            "charts": result.get("charts", []),
            "sources": result.get("sources", []),
            "source_timestamp": result.get("source_timestamp"),
            "provider_meta": result.get("provider_meta"),
            "proposed_action": result.get("proposed_action"),
            "suggested_actions": result.get("suggested_actions", []),
        }
        yield f"event: meta\ndata: {json.dumps(meta_payload, default=str)}\n\n"

        full_text = result.get("answer") or ""
        chunk_size = 48
        for i in range(0, len(full_text), chunk_size):
            delta = full_text[i:i + chunk_size]
            yield f"event: chunk\ndata: {json.dumps({'delta': delta})}\n\n"
            await asyncio.sleep(0.01)

        yield f"event: done\ndata: {json.dumps({'conversation_id': result.get('conversation_id'), 'answer': full_text})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/assistant/actions/{action_token}/confirm")
def confirm_assistant_action(
    action_token: str,
    current_user: User = Depends(require_copilot_user),
    db: Session = Depends(get_db),
):
    return AIAssistantEngine.confirm_pending_action(db=db, action_token=action_token, current_user=current_user)


@router.post("/assistant/actions/{action_token}/cancel")
def cancel_assistant_action(
    action_token: str,
    current_user: User = Depends(require_copilot_user),
    db: Session = Depends(get_db),
):
    return AIAssistantEngine.cancel_pending_action(db=db, action_token=action_token, current_user=current_user)
