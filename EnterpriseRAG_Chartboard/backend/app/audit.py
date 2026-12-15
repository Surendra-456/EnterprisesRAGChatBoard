import logging

from sqlalchemy.orm import Session

from app.models import AuditEvent
from app.schemas import Principal

logger = logging.getLogger("enterprise_rag.audit")


def record_audit(db: Session, principal: Principal, action: str, resource_id: str | None = None) -> None:
    db.add(
        AuditEvent(
            tenant_id=principal.tenant_id,
            actor_id=principal.subject,
            action=action,
            resource_id=resource_id,
        )
    )
    db.commit()
    logger.info("audit action=%s tenant=%s actor=%s", action, principal.tenant_id, principal.subject)
