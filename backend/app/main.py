from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import get_settings
from .db import SessionLocal, init_db
from .routers import auth, crm, devices, system, testing, ws
from .security import ensure_admin, secret_key
from .services import devices as dsvc
from .services.events import bus

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("byhkn")


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    init_db()
    secret_key()
    with SessionLocal() as db:
        pw = ensure_admin(db)
    if pw:
        log.warning("İlk yönetici oluşturuldu. Kullanıcı: %s — parola %s dosyasına yazıldı.",
                    s.admin_username, s.data_dir / "initial-admin-password.txt")
    if s.is_simulated:
        log.warning("=" * 70)
        log.warning("SİMÜLASYON MODU: gerçek Android cihaz ÇALIŞTIRILMAZ. Yalnızca geliştirme içindir.")
        log.warning("=" * 70)
    bus.bind_loop(asyncio.get_running_loop())
    dsvc.recover_on_startup()
    if app.state.start_reconciler:
        dsvc.start_reconciler()
    yield
    dsvc.stop_reconciler()


def create_app(start_reconciler: bool = True) -> FastAPI:
    s = get_settings()
    app = FastAPI(title="BY-HKN Virtual Device Lab API", version="1.0.0", lifespan=lifespan,
                  docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)
    app.state.start_reconciler = start_reconciler
    if s.cors_origins:
        app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in s.cors_origins.split(",")],
                           allow_credentials=False, allow_methods=["*"], allow_headers=["Authorization", "Content-Type"])

    @app.middleware("http")
    async def security_headers(request: Request, call_next):  # noqa: ANN001
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        return resp

    @app.exception_handler(RequestValidationError)
    async def validation_handler(_: Request, exc: RequestValidationError):
        msgs = []
        for e in exc.errors():
            loc = ".".join(str(x) for x in e.get("loc", []) if x != "body")
            msgs.append(f"{loc}: {e.get('msg', '').replace('Value error, ', '')}")
        return JSONResponse(status_code=422, content={"detail": "Geçersiz veri — " + "; ".join(msgs)})

    for r in (auth.router, devices.router, system.router, crm.router, testing.router, ws.router):
        app.include_router(r)
    return app


app = create_app()
