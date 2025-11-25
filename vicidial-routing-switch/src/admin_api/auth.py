"""Authentication and authorization for Admin API"""

from datetime import datetime, timedelta
from typing import Optional, Dict
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
import os
import structlog

logger = structlog.get_logger()

# Configuration
SECRET_KEY = os.getenv("SECRET_KEY", "dev_secret_key_change_in_production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("TOKEN_EXPIRE_MINUTES", "60"))

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# OAuth2 scheme
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against hash"""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Hash a password"""
    return pwd_context.hash(password)


async def authenticate_user(db, username: str, password: str) -> Optional[Dict]:
    """Authenticate user with username and password"""
    user = await db.get_user_by_username(username)
    if not user:
        return None
    if not verify_password(password, user["password_hash"]):
        return None
    
    # Update last login
    await db.update_last_login(user["id"])
    
    return user


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """Create JWT access token"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


async def get_current_user(token: str = Depends(oauth2_scheme)) -> Dict:
    """Get current user from JWT token"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        role: str = payload.get("role")
        
        if username is None:
            raise credentials_exception
        
        return {
            "username": username,
            "role": role
        }
    except JWTError:
        raise credentials_exception


async def get_current_active_user(current_user: Dict = Depends(get_current_user)) -> Dict:
    """Ensure user is active"""
    # In production, you would check if user is still active in database
    return current_user


async def get_current_admin_user(current_user: Dict = Depends(get_current_user)) -> Dict:
    """Ensure user has admin role"""
    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient privileges"
        )
    return current_user


async def get_current_operator_user(current_user: Dict = Depends(get_current_user)) -> Dict:
    """Ensure user has at least operator role"""
    if current_user["role"] not in ["admin", "operator"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient privileges"
        )
    return current_user


def check_permission(user_role: str, required_permission: str) -> bool:
    """Check if user role has required permission"""
    permissions = {
        "admin": [
            "carriers.create", "carriers.update", "carriers.delete",
            "routing_rules.create", "routing_rules.update", "routing_rules.delete",
            "alert_rules.create", "alert_rules.update", "alert_rules.delete",
            "users.create", "users.update", "users.delete",
            "system.recalculate", "system.restart",
            "audit.view"
        ],
        "operator": [
            "carriers.update", "carriers.enable", "carriers.disable",
            "routing_rules.update",
            "alert_rules.update",
            "system.recalculate"
        ],
        "viewer": [
            "carriers.view",
            "routing_rules.view",
            "alert_rules.view",
            "metrics.view",
            "dashboard.view"
        ]
    }
    
    user_permissions = permissions.get(user_role, [])
    
    # Check exact permission or wildcard
    if required_permission in user_permissions:
        return True
    
    # Check wildcard permissions (e.g., "carriers.*" matches "carriers.view")
    permission_parts = required_permission.split(".")
    if len(permission_parts) == 2:
        wildcard = f"{permission_parts[0]}.*"
        if wildcard in user_permissions:
            return True
    
    return False