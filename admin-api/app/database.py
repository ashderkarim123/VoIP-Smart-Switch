"""Database models and connection for Admin API"""
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from app.config import settings

# Create engine
engine = create_engine(
    settings.mysql_url,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
    pool_recycle=3600
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """Get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Import models from scoring worker (reuse same models)
# In production, consider a shared models package
from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, Enum, BigInteger, Text, ForeignKey
from datetime import datetime


class Carrier(Base):
    """Carrier model"""
    __tablename__ = "carriers"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    sip_uri = Column(String(255), nullable=False)
    priority = Column(Integer, default=100)
    enabled = Column(Boolean, default=True)
    max_concurrent_calls = Column(Integer, default=0)
    max_daily_calls = Column(Integer, default=0)
    cost_per_minute = Column(Float, default=0.0)
    region = Column(String(50), default="US")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Dispatcher(Base):
    """Dispatcher model"""
    __tablename__ = "dispatcher"
    
    id = Column(Integer, primary_key=True, index=True)
    setid = Column(Integer, default=1)
    destination = Column(String(255), nullable=False)
    flags = Column(Integer, default=0)
    priority = Column(Integer, default=0)
    attrs = Column(String(255), default="")
    description = Column(String(255), default="")
    socket = Column(String(128))


class CarrierMetric(Base):
    """Carrier metric model"""
    __tablename__ = "carrier_metrics"
    
    carrier_id = Column(Integer, primary_key=True)
    window_start = Column(DateTime, nullable=False)
    window_duration_minutes = Column(Integer, default=60)
    calls_total = Column(Integer, default=0)
    calls_answered = Column(Integer, default=0)
    calls_failed = Column(Integer, default=0)
    calls_rejected = Column(Integer, default=0)
    calls_timeout = Column(Integer, default=0)
    calls_unavailable = Column(Integer, default=0)
    asr = Column(Float, default=0.0)
    acd = Column(Float, default=0.0)
    fail_rate = Column(Float, default=0.0)
    avg_routing_time_ms = Column(Float, default=0.0)
    score = Column(Float, default=0.0)
    score_short_window = Column(Float, default=0.0)
    score_long_window = Column(Float, default=0.0)
    circuit_breaker_state = Column(Enum('closed', 'open', 'half_open'), default='closed')
    circuit_breaker_opened_at = Column(DateTime)
    consecutive_failures = Column(Integer, default=0)
    last_call_at = Column(DateTime)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class RoutingOverride(Base):
    """Routing override model"""
    __tablename__ = "routing_overrides"
    
    id = Column(Integer, primary_key=True, index=True)
    rule_name = Column(String(100), nullable=False)
    pattern = Column(String(100), nullable=False)
    carrier_id = Column(Integer, ForeignKey('carriers.id'), nullable=False)
    priority = Column(Integer, default=100)
    enabled = Column(Boolean, default=True)
    valid_from = Column(DateTime)
    valid_until = Column(DateTime)
    created_by = Column(String(100), default="system")
    created_at = Column(DateTime, default=datetime.utcnow)


class AuditLog(Base):
    """Audit log model"""
    __tablename__ = "audit_log"
    
    id = Column(BigInteger, primary_key=True, index=True)
    entity_type = Column(String(50), nullable=False)
    entity_id = Column(Integer, nullable=False)
    action = Column(String(50), nullable=False)
    old_value = Column(Text)
    new_value = Column(Text)
    user_id = Column(String(100), default="system")
    ip_address = Column(String(45))
    user_agent = Column(String(255))
    created_at = Column(DateTime, default=datetime.utcnow)
