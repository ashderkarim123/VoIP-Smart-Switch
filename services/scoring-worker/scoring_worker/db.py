from __future__ import annotations

import logging
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from .config import get_settings


log = logging.getLogger(__name__)

_settings = get_settings()
_ENGINE = create_engine(
    f"mysql+pymysql://{_settings.mysql_user}:{_settings.mysql_password}@{_settings.mysql_host}:{_settings.mysql_port}/{_settings.mysql_db}",
    pool_pre_ping=True,
    pool_recycle=3600,
    echo=False,
)
SessionLocal = sessionmaker(bind=_ENGINE, autoflush=False, autocommit=False, future=True)


@contextmanager
def get_db_session():
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        log.exception("Rolling back DB transaction")
        raise
    finally:
        session.close()
