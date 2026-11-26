from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.core.permissions import get_current_user, require_admin
from app.models.auth import User, Store, StoreMembership
from app.schemas.auth import (
    UserCreate,
    UserLogin,
    Token,
    UserResponse,
    PasswordChangeRequest,
    ProfileUpdateRequest,
    StoreResponse,
    StoreCreate,
    RefreshTokenRequest,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication & User Management"])


def enrich_user_response(user: User, db: Session) -> dict:
    memberships = (
        db.query(StoreMembership)
        .filter(StoreMembership.user_id == user.id)
        .all()
    )
    store_ids = [m.store_id for m in memberships]
    stores = db.query(Store).filter(Store.id.in_(store_ids), Store.is_active == True).all() if store_ids else []

    return {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "full_name": user.full_name,
        "role": user.role,
        "is_active": user.is_active,
        "is_superuser": user.is_superuser,
        "created_at": user.created_at,
        "stores": [StoreResponse.model_validate(s) for s in stores]
    }


@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
def register(user_in: UserCreate, db: Session = Depends(get_db)):
    user = AuthService.register_user(db, user_in)
    enriched = enrich_user_response(user, db)
    auth_data = AuthService.authenticate_user(db, UserLogin(username_or_email=user_in.username, password=user_in.password))
    return {
        "access_token": auth_data["access_token"],
        "refresh_token": auth_data["refresh_token"],
        "token_type": "bearer",
        "user": enriched
    }


@router.post("/login", response_model=Token)
def login(creds: UserLogin, db: Session = Depends(get_db)):
    auth_data = AuthService.authenticate_user(db, creds)
    enriched = enrich_user_response(auth_data["user"], db)
    return {
        "access_token": auth_data["access_token"],
        "refresh_token": auth_data["refresh_token"],
        "token_type": "bearer",
        "user": enriched
    }


@router.post("/refresh", response_model=Token)
def refresh_token(req: RefreshTokenRequest, db: Session = Depends(get_db)):
    auth_data = AuthService.refresh_token(db, req.refresh_token)
    enriched = enrich_user_response(auth_data["user"], db)
    return {
        "access_token": auth_data["access_token"],
        "refresh_token": auth_data["refresh_token"],
        "token_type": "bearer",
        "user": enriched
    }


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return enrich_user_response(current_user, db)


@router.put("/profile", response_model=UserResponse)
def update_profile(
    req: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    user = AuthService.update_profile(db, current_user, req)
    return enrich_user_response(user, db)


@router.put("/change-password")
def change_password(
    req: PasswordChangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    AuthService.change_password(db, current_user, req)
    return {"message": "Password changed successfully."}


@router.get("/stores", response_model=List[StoreResponse])
def get_user_stores(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.is_superuser or current_user.role.value == "admin":
        stores = db.query(Store).filter(Store.is_active == True).all()
    else:
        memberships = db.query(StoreMembership).filter(StoreMembership.user_id == current_user.id).all()
        store_ids = [m.store_id for m in memberships]
        stores = db.query(Store).filter(Store.id.in_(store_ids), Store.is_active == True).all() if store_ids else []
    return stores


@router.post("/stores", response_model=StoreResponse, status_code=status.HTTP_201_CREATED)
def create_store(
    req: StoreCreate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    return AuthService.create_store(db, current_user, req)
