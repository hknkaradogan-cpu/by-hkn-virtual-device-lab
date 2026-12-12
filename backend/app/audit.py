from __future__ import annotations

from fastapi import Request
from sqlalchemy.orm import Session

from .models import AuditLog


def audit(db: Session, request: Request | None, action: str, target: str = "", detail: str = "", username: str = "") -> None:
    from .security import client_ip

    if request is not None and not username:
        u = getattr(request.state, "user", None)
        username = u.username if u else ""
    db.add(
        AuditLog(
            username=username,
            action=action,
            target=str(target)[:128],
            detail=detail[:4000],
            ip=client_ip(request) if request is not None else "",
        )
    )
    db.commit()
