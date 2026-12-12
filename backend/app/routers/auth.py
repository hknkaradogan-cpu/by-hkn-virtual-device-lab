from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..db import get_db
from ..models import AuthSession, User, utcnow
from ..security import (client_ip, create_token, current_user, hash_password, is_locked, record_attempt,
                        validate_password_strength, verify_password)

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class PasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(max_length=256)


@router.post("/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    key = f"{body.username.lower()}|{ip}"
    if is_locked(db, key):
        audit(db, request, "giris_kilitli", body.username, username=body.username)
        raise HTTPException(429, "Çok fazla hatalı deneme. Lütfen 15 dakika sonra tekrar deneyin.")
    user = db.scalar(select(User).where(User.username == body.username))
    if not user or not user.is_active or not verify_password(body.password, user.password_hash):
        record_attempt(db, key, False)
        audit(db, request, "giris_basarisiz", body.username, username=body.username)
        raise HTTPException(401, "Kullanıcı adı veya parola hatalı.")
    record_attempt(db, key, True)
    token, exp = create_token(db, user, ip, request.headers.get("user-agent", ""))
    audit(db, request, "giris", user.username, username=user.username)
    return {"access_token": token, "token_type": "bearer", "expires_at": exp.isoformat(),
            "user": {"id": user.id, "username": user.username, "role": user.role}}


@router.post("/logout")
def logout(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = db.get(AuthSession, request.state.session_id)
    if s:
        s.revoked = True
        db.commit()
    audit(db, request, "cikis", user.username)
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "username": user.username, "role": user.role}


@router.post("/change-password")
def change_password(body: PasswordIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(400, "Mevcut parola hatalı.")
    validate_password_strength(body.new_password)
    user.password_hash = hash_password(body.new_password)
    # Diğer tüm oturumları kapat
    for s in db.scalars(select(AuthSession).where(AuthSession.user_id == user.id, AuthSession.id != request.state.session_id)):
        s.revoked = True
    db.commit()
    audit(db, request, "parola_degisti", user.username)
    return {"ok": True}


@router.get("/sessions")
def sessions(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(AuthSession).where(AuthSession.user_id == user.id, AuthSession.revoked.is_(False),
                                                AuthSession.expires_at > utcnow()).order_by(AuthSession.created_at.desc()))
    return [{"id": s.id[:8], "created_at": s.created_at.isoformat(), "expires_at": s.expires_at.isoformat(),
             "ip": s.ip, "user_agent": s.user_agent} for s in rows]


@router.post("/sessions/revoke-all")
def revoke_all(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    for s in db.scalars(select(AuthSession).where(AuthSession.user_id == user.id)):
        s.revoked = True
    db.commit()
    audit(db, request, "tum_oturumlar_kapatildi", user.username)
    return {"ok": True}
