"""Password hashing, JWT token handling, and 3-tier RBAC dependencies."""
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.models.entities import User

ALGORITHM = "HS256"
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
bearer_scheme = HTTPBearer(auto_error=False)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def create_access_token(user_id: int, username: str, role_level: str) -> str:
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {
        "sub": str(user_id),
        "username": username,
        "role_level": role_level,
        "exp": expire,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="未登录或登录凭证缺失",
        )
    settings = get_settings()
    try:
        payload = jwt.decode(credentials.credentials, settings.secret_key, algorithms=[ALGORITHM])
        user_id = int(payload.get("sub", 0))
    except (JWTError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="登录凭证无效或已过期，请重新登录",
        )

    user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="账号不存在或已停用",
        )
    return user


def require_l1_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role_level != "L1":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="仅 L1 高管/系统管理员可执行此操作",
        )
    return current_user


def visible_owner_crm_ids(user: User, db: Session) -> Optional[list[str]]:
    """Return list of CRM owner IDs visible to the user, or None for L1 global access."""
    if user.role_level == "L1":
        return None
    if user.role_level == "L2":
        members = (
            db.query(User.crm_sales_id)
            .filter(User.department_id == user.department_id, User.crm_sales_id.isnot(None))
            .all()
        )
        ids = [m[0] for m in members if m[0]]
        if user.crm_sales_id and user.crm_sales_id not in ids:
            ids.append(user.crm_sales_id)
        return ids or ["__NONE__"]
    # L3 personal level
    return [user.crm_sales_id] if user.crm_sales_id else ["__NONE__"]
