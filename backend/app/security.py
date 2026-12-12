"""Kimlik doğrulama: bcrypt parola, JWT + iptal edilebilir oturum, giriş kilitleme."""
from __future__ import annotations

import datetime as dt
import os
import secrets
from pathlib import Path

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import AuthSession, LoginAttempt, User, utcnow

ALGO = "HS256"
_bearer = HTTPBearer(auto_error=False)
_secret_cache: str | None = None


def secret_key() -> str:
    global _secret_cache
    s = get_settings()
    if s.secret_key:
        if len(s.secret_key) < 32:
            raise RuntimeError("BYHKN_SECRET_KEY en az 32 karakter olmalı.")
        return s.secret_key
    if _secret_cache:
        return _secret_cache
    path: Path = s.data_dir / "secret.key"
    if path.exists():
        _secret_cache = path.read_text().strip()
    else:
        _secret_cache = secrets.token_urlsafe(48)
        path.write_text(_secret_cache)
        path.chmod(0o600)
    return _secret_cache


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt(rounds=12)).decode()


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), hashed.encode())
    except ValueError:
        return False


def validate_password_strength(pw: str) -> None:
    if len(pw) < 10:
        raise HTTPException(400, "Parola en az 10 karakter olmalı.")
    if pw.lower() in {"admin12345", "password123", "1234567890", "qwerty12345"}:
        raise HTTPException(400, "Bu parola çok yaygın, başka bir parola seçin.")


def give_to_data_dir_owner(path: Path) -> None:
    """Dosyayı data klasörünün sahibine devreder.

    API konteyneri root olarak çalışır; aksi halde 0600 izinli dosyayı ana makinedeki
    kullanıcı (ör. `cat data/initial-admin-password.txt`) okuyamaz. İzin 0600 kalır.
    """
    try:
        st = path.parent.stat()
        if hasattr(os, "chown") and (path.stat().st_uid != st.st_uid or path.stat().st_gid != st.st_gid):
            os.chown(path, st.st_uid, st.st_gid)
    except (PermissionError, OSError):
        pass  # root değilsek dosya zaten bizimdir


def ensure_admin(db: Session) -> str | None:
    """İlk çalıştırmada yönetici hesabı oluşturur. Üretilen parolayı döndürür."""
    if db.scalar(select(User).limit(1)):
        return None
    s = get_settings()
    pw = s.admin_password
    generated = None
    if not pw:
        pw = secrets.token_urlsafe(12)
        generated = pw
        p = s.data_dir / "initial-admin-password.txt"
        p.write_text(f"Kullanıcı: {s.admin_username}\nParola: {pw}\n(Girişten sonra parolayı değiştirin ve bu dosyayı silin.)\n")
        p.chmod(0o600)
        give_to_data_dir_owner(p)
    db.add(User(username=s.admin_username, password_hash=hash_password(pw), role="admin"))
    db.commit()
    return generated


def is_locked(db: Session, key: str) -> bool:
    s = get_settings()
    since = utcnow() - dt.timedelta(minutes=s.login_lock_minutes)
    rows = db.scalars(
        select(LoginAttempt).where(LoginAttempt.key == key, LoginAttempt.at >= since).order_by(LoginAttempt.at.desc())
    ).all()
    fails = 0
    for r in rows:
        if r.success:
            break
        fails += 1
    return fails >= s.login_max_failures


def record_attempt(db: Session, key: str, success: bool) -> None:
    db.add(LoginAttempt(key=key, success=success))
    db.commit()


def create_token(db: Session, user: User, ip: str = "", ua: str = "") -> tuple[str, dt.datetime]:
    s = get_settings()
    jti = secrets.token_hex(16)
    exp = utcnow() + dt.timedelta(minutes=s.token_ttl_minutes)
    db.add(AuthSession(id=jti, user_id=user.id, expires_at=exp, ip=ip[:64], user_agent=ua[:255]))
    db.commit()
    token = jwt.encode(
        {"sub": str(user.id), "jti": jti, "exp": exp.replace(tzinfo=dt.timezone.utc)}, secret_key(), algorithm=ALGO
    )
    return token, exp


def decode_token(db: Session, token: str) -> tuple[User, AuthSession]:
    try:
        payload = jwt.decode(token, secret_key(), algorithms=[ALGO])
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Oturum geçersiz veya süresi dolmuş.")
    sess = db.get(AuthSession, payload.get("jti", ""))
    if not sess or sess.revoked or sess.expires_at < utcnow():
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Oturum kapatılmış veya süresi dolmuş.")
    user = db.get(User, int(payload["sub"]))
    if not user or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Kullanıcı devre dışı.")
    return user, sess


def current_user(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    if not creds:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Giriş yapmanız gerekiyor.")
    user, sess = decode_token(db, creds.credentials)
    request.state.user = user
    request.state.session_id = sess.id
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bu işlem için yönetici yetkisi gerekiyor.")
    return user


def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-real-ip") or request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return fwd or (request.client.host if request.client else "")
