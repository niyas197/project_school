# app/utils/audit.py
import json
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.models import AuditLog, AuditEntity, AuditAction

def log_audit(
    db: Session,
    *,
    group_id: int,
    entity: AuditEntity,
    action: AuditAction,
    actor_id: int | None,
    entity_id: int | None = None,
    before: dict | None = None,
    after: dict | None = None,
):
    row = AuditLog(
        group_id=group_id,
        entity=entity,
        entity_id=entity_id,
        action=action,
        actor_id=actor_id,
        at=datetime.now(timezone.utc),
        before=json.dumps(before) if before else None,
        after=json.dumps(after) if after else None,
    )
    db.add(row)
    db.commit()
