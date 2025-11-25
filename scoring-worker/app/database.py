"""Database models and connection"""
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Boolean, Enum, BigInteger, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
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


class CallEvent(Base):
    """Call event model"""
    __tablename__ = "call_events"
    
    id = Column(BigInteger, primary_key=True, index=True)
    carrier_id = Column(Integer, index=True)
    call_id = Column(String(128), nullable=False, index=True)
    from_user = Column(String(64))
    to_user = Column(String(64), nullable=False)
    destination_uri = Column(String(255))
    sip_code = Column(Integer)
    sip_reason = Column(String(128))
    start_ts = Column(DateTime, nullable=False, index=True)
    answer_ts = Column(DateTime)
    end_ts = Column(DateTime)
    duration_seconds = Column(Integer, default=0)
    answered = Column(Boolean, default=False, index=True)
    routing_time_ms = Column(Integer)
    kamailio_node = Column(String(64))
    failover_count = Column(Integer, default=0)
    error_type = Column(String(32))
    created_at = Column(DateTime, default=datetime.utcnow)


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


class CarrierDailyStats(Base):
    """Daily statistics model"""
    __tablename__ = "carrier_daily_stats"
    
    id = Column(Integer, primary_key=True, index=True)
    carrier_id = Column(Integer, nullable=False, index=True)
    stat_date = Column(DateTime, nullable=False, index=True)
    calls_total = Column(Integer, default=0)
    calls_answered = Column(Integer, default=0)
    total_duration_seconds = Column(BigInteger, default=0)
    total_cost = Column(Float, default=0.0)
    avg_asr = Column(Float, default=0.0)
    avg_acd = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)


def get_db():
    """Get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
