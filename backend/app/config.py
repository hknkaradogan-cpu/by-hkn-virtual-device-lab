"""BY-HKN Virtual Device Lab — yapılandırma.

Tüm ayarlar ortam değişkenlerinden (veya .env dosyasından) okunur.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="BYHKN_", extra="ignore")

    # Genel
    app_name: str = "BY-HKN Virtual Device Lab"
    timezone: str = "Europe/Istanbul"  # raporlarda gösterilecek saat dilimi
    data_dir: Path = Path("./data")
    database_url: str = ""  # boşsa data_dir/byhkn.db (SQLite). PostgreSQL: postgresql+psycopg://...

    # Güvenlik
    secret_key: str = ""  # boşsa data_dir/secret.key içinde rastgele üretilir
    token_ttl_minutes: int = 480
    admin_username: str = "admin"
    admin_password: str = ""  # boşsa rastgele üretilir ve data_dir/initial-admin-password.txt'ye yazılır
    login_max_failures: int = 5
    login_lock_minutes: int = 15
    cors_origins: str = ""  # virgülle ayrılmış; boş = yalnızca aynı köken (nginx arkasında)

    # Sanallaştırma çalışma zamanı: "redroid" (gerçek) veya "simulated" (yalnızca geliştirme/test)
    runtime: str = "redroid"  # redroid, host-adb veya simulated
    adb_server_socket: str = ""  # tcp:host.docker.internal:5037
    docker_network: str = "byhkn-devices"
    redroid_image_template: str = "redroid/redroid:{version}-latest"
    android_versions: str = "11.0.0,12.0.0,13.0.0,14.0.0,15.0.0"
    container_prefix: str = "byhkn-dev-"
    boot_timeout_seconds: int = 240
    adb_path: str = "adb"

    # Kapasite koruması
    reserve_ram_mb: int = 2048          # ana sisteme bırakılacak RAM
    reserve_cpu_percent: int = 15       # ana sisteme bırakılacak CPU payı
    per_device_overhead_mb: int = 350   # konteyner + ADB ek yükü
    min_free_disk_gb_per_device: float = 3.0
    max_running_devices: int = 0        # 0 = yalnızca kaynaklara göre sınırla
    max_bulk_profiles: int = 500

    # Canlı ekran
    stream_max_active: int = 16
    stream_grid_width: int = 240
    stream_grid_fps: float = 1.0
    stream_focus_width: int = 720
    stream_focus_fps: float = 4.0

    # Dosya yükleme
    max_apk_mb: int = 300

    @property
    def db_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite:///{(self.data_dir / 'byhkn.db').as_posix()}"

    @property
    def android_version_list(self) -> list[str]:
        return [v.strip() for v in self.android_versions.split(",") if v.strip()]

    @property
    def is_simulated(self) -> bool:
        return self.runtime.lower() == "simulated"


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.data_dir.mkdir(parents=True, exist_ok=True)
    for sub in ("apks", "screens", "recordings", "logs", "reports"):
        (s.data_dir / sub).mkdir(exist_ok=True)
    return s
