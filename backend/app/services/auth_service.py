from datetime import datetime, timezone
from typing import Optional, List
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.core.security import verify_password, get_password_hash, create_access_token, create_refresh_token, decode_token
from app.core.config import settings
from app.models.auth import User, Store, StoreMembership, UserRole, AuditLog
from app.schemas.auth import UserCreate, UserLogin, PasswordChangeRequest, ProfileUpdateRequest, StoreCreate, StoreUpdate


class AuthService:
    @staticmethod
    def register_user(db: Session, user_in: UserCreate) -> User:
        # Check if username or email already exists
        existing_email = db.query(User).filter(User.email == user_in.email).first()
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A user with this email already exists."
            )
        existing_username = db.query(User).filter(User.username == user_in.username).first()
        if existing_username:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A user with this username already exists."
            )

        # First user is automatically system Admin & Superuser
        total_users = db.query(User).count()
        is_first = total_users == 0

        # Enforce that public self-registration is disabled / owner becomes MANAGER
        if not is_first and user_in.role == UserRole.STAFF:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Public registration is restricted. Staff and Managers must be provisioned through approved Store Onboarding or Team Management."
            )

        assigned_role = UserRole.MANAGER
        is_superuser = False

        user = User(
            email=user_in.email,
            username=user_in.username,
            hashed_password=get_password_hash(user_in.password),
            full_name=user_in.full_name,
            role=assigned_role,
            is_active=True,
            is_superuser=is_superuser,
            last_login=datetime.now(timezone.utc)
        )
        db.add(user)
        db.flush()

        # Check or create default store
        store_name = user_in.store_name or settings.DEFAULT_STORE_NAME
        default_store = db.query(Store).filter(Store.is_active == True).first()
        if not default_store:
            store_code = "STR-001"
            default_store = Store(
                name=store_name,
                code=store_code,
                currency=settings.DEFAULT_CURRENCY,
                tax_rate=settings.DEFAULT_TAX_RATE,
                is_active=True
            )
            db.add(default_store)
            db.flush()

        # Link user to store with Admin/Manager role
        membership = StoreMembership(
            user_id=user.id,
            store_id=default_store.id,
            role=assigned_role,
            is_default=True
        )
        db.add(membership)

        # Log audit
        audit = AuditLog(
            store_id=default_store.id,
            user_id=user.id,
            action="USER_REGISTERED",
            entity_type="User",
            entity_id=str(user.id),
            details={"email": user.email, "role": assigned_role.value}
        )
        db.add(audit)

        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def authenticate_user(db: Session, creds: UserLogin) -> dict:
        user = (
            db.query(User)
            .filter((User.email == creds.username_or_email) | (User.username == creds.username_or_email))
            .first()
        )
        if not user or not verify_password(creds.password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect username/email or password.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if getattr(user, "requires_password_setup", False):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account activation pending. Please set your password using your activation link before signing in."
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Account is deactivated. Contact store administrator."
            )

        user.last_login = datetime.now(timezone.utc)
        db.commit()

        token_ver = getattr(user, "token_version", 0)
        claims = {
            "email": user.email,
            "username": user.username,
            "role": user.role.value,
            "tv": token_ver,
        }
        access_token = create_access_token(subject=user.id, claims=claims)
        refresh_token = create_refresh_token(subject=user.id, token_version=token_ver)

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "user": user
        }

    @staticmethod
    def authenticate_portal_user(db: Session, creds: UserLogin, expected_role: UserRole) -> dict:
        """
        Strict portal-isolated authentication:
        1. Authenticates password and ensures account is active.
        2. Validates database role strictly matches expected_role (no superuser cross-portal bypass).
        3. Validates active StoreMembership and active Store access.
        4. Records a login audit event.
        """
        auth_data = AuthService.authenticate_user(db, creds)
        user: User = auth_data["user"]
        actual_role = user.role.value if hasattr(user.role, "value") else str(user.role)

        if actual_role.lower() != expected_role.value.lower():
            portal_labels = {
                UserRole.STAFF: "Staff Portal",
                UserRole.MANAGER: "Manager Portal",
                UserRole.PLATFORM_ADMIN: "Platform Admin Portal",
            }
            target_label = portal_labels.get(expected_role, expected_role.value)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Your account does not have permission to sign in through the {target_label}."
            )

        if expected_role == UserRole.PLATFORM_ADMIN:
            db.add(AuditLog(
                store_id=None,
                user_id=user.id,
                action="PLATFORM_ADMIN_PORTAL_LOGIN",
                entity_type="User",
                entity_id=str(user.id),
                details={"portal": expected_role.value, "username": user.username}
            ))
            db.commit()
            return auth_data

        # Strictly require an active StoreMembership in an active Store (no fallback to unrelated stores!)
        active_store = (
            db.query(Store)
            .join(StoreMembership, StoreMembership.store_id == Store.id)
            .filter(
                StoreMembership.user_id == user.id,
                StoreMembership.is_active == True,
                Store.is_active == True,
            )
            .first()
        )
        if not active_store:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No active store assignment found for this account. Contact your Store or Platform Administrator."
            )

        audit = AuditLog(
            store_id=active_store.id,
            user_id=user.id,
            action=f"{expected_role.value.upper()}_PORTAL_LOGIN",
            entity_type="User",
            entity_id=str(user.id),
            details={"portal": expected_role.value, "username": user.username}
        )
        db.add(audit)
        db.commit()

        return auth_data

    @staticmethod
    def refresh_token(db: Session, refresh_token_str: str) -> dict:
        payload = decode_token(refresh_token_str)
        if not payload or payload.get("type") != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired refresh token."
            )
        user_id = payload.get("sub")
        user = db.query(User).filter(User.id == int(user_id)).first()
        if not user or not user.is_active or getattr(user, "requires_password_setup", False):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found or inactive."
            )
        if payload.get("tv", 0) != getattr(user, "token_version", 0):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh session has been revoked. Please sign in again."
            )

        token_ver = getattr(user, "token_version", 0)
        claims = {
            "email": user.email,
            "username": user.username,
            "role": user.role.value,
            "tv": token_ver,
        }
        new_access = create_access_token(subject=user.id, claims=claims)
        new_refresh = create_refresh_token(subject=user.id, token_version=token_ver)
        return {
            "access_token": new_access,
            "refresh_token": new_refresh,
            "token_type": "bearer",
            "user": user
        }

    @staticmethod
    def change_password(db: Session, user: User, req: PasswordChangeRequest) -> bool:
        if not verify_password(req.old_password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Existing password does not match."
            )
        user.hashed_password = get_password_hash(req.new_password)
        db.commit()
        return True

    @staticmethod
    def update_profile(db: Session, user: User, req: ProfileUpdateRequest) -> User:
        if req.email and req.email != user.email:
            existing = db.query(User).filter(User.email == req.email, User.id != user.id).first()
            if existing:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Email already in use."
                )
            user.email = req.email
        if req.full_name:
            user.full_name = req.full_name
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def create_store(db: Session, user: User, req: StoreCreate) -> Store:
        count = db.query(Store).count()
        code = f"STR-{(count + 1):03d}"
        store = Store(
            name=req.name,
            code=code,
            address=req.address,
            phone=req.phone,
            email=req.email,
            currency=req.currency,
            tax_rate=req.tax_rate,
            is_active=True
        )
        db.add(store)
        db.flush()

        membership = StoreMembership(
            user_id=user.id,
            store_id=store.id,
            role=user.role,
            is_default=False
        )
        db.add(membership)
        db.add(AuditLog(
            store_id=store.id,
            user_id=user.id,
            action="STORE_CREATED",
            entity_type="Store",
            entity_id=str(store.id),
            details={"name": store.name, "code": store.code}
        ))
        db.commit()
        db.refresh(store)
        return store

    @staticmethod
    def update_store(db: Session, user: User, store_id: int, req: StoreUpdate) -> Store:
        store = db.query(Store).filter(Store.id == store_id).first()
        if not store:
            raise HTTPException(status_code=404, detail="Store not found.")

        update_data = req.model_dump(exclude_unset=True)
        if user.role != UserRole.PLATFORM_ADMIN:
            update_data.pop("is_active", None)
        for field, value in update_data.items():
            setattr(store, field, value)

        db.add(AuditLog(
            store_id=store.id,
            user_id=user.id,
            action="STORE_UPDATED",
            entity_type="Store",
            entity_id=str(store.id),
            details=update_data
        ))
        db.commit()
        db.refresh(store)
        return store
