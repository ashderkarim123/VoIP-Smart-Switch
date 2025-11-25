"""Audit logger for Admin API"""

from typing import Dict, Any, Optional
import structlog

logger = structlog.get_logger()


class AuditLogger:
    """Service for logging audit trail"""
    
    def __init__(self, db):
        self.db = db
    
    async def log_action(
        self,
        user_id: Optional[int] = None,
        username: Optional[str] = None,
        action: str = None,
        entity_type: Optional[str] = None,
        entity_id: Optional[int] = None,
        old_value: Optional[Dict[str, Any]] = None,
        new_value: Optional[Dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None
    ) -> int:
        """Log an audit trail entry"""
        
        try:
            audit_id = await self.db.create_audit_log(
                user_id=user_id,
                username=username,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                old_value=old_value,
                new_value=new_value,
                ip_address=ip_address,
                user_agent=user_agent
            )
            
            logger.info(
                "Audit log created",
                audit_id=audit_id,
                user=username,
                action=action,
                entity=f"{entity_type}:{entity_id}" if entity_type else None
            )
            
            return audit_id
            
        except Exception as e:
            logger.error(
                "Failed to create audit log",
                error=str(e),
                action=action,
                user=username
            )
            return 0