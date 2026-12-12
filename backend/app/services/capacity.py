"""Kapasite planlayıcı: kaynak yetmiyorsa cihaz başlatmayı güvenli şekilde reddeder.

Kural: "100 profil" ≠ "100 eşzamanlı cihaz". Profil oluşturmak ücretsizdir; başlatmak kaynak ister.
"""
from __future__ import annotations

import os
import threading
import time
from collections import deque
from dataclasses import asdict, dataclass

import psutil

from ..config import get_settings


@dataclass
class HostResources:
    cpu_count: int
    cpu_percent: float
    ram_total_mb: int
    ram_available_mb: int
    disk_total_gb: float
    disk_free_gb: float
    load_avg_1m: float


@dataclass
class CapacityDecision:
    allowed: bool
    reason: str
    needed_ram_mb: int
    available_ram_mb: int
    needed_cpus: float
    available_cpus: float
    estimated_max_concurrent: int


_cpu_samples: deque[float] = deque(maxlen=5)
_sampler_started = False
_sampler_lock = threading.Lock()


def _ensure_sampler() -> None:
    """CPU'yu 2 sn aralıkla örnekler; kararlar anlık sıçramalara değil ~10 sn ortalamasına dayanır."""
    global _sampler_started
    with _sampler_lock:
        if _sampler_started:
            return
        _sampler_started = True
    psutil.cpu_percent(interval=None)

    def loop() -> None:
        while True:
            time.sleep(2)
            _cpu_samples.append(psutil.cpu_percent(interval=None))

    threading.Thread(target=loop, daemon=True, name="byhkn-cpu").start()


def cpu_percent_avg() -> float:
    _ensure_sampler()
    if not _cpu_samples:
        return 0.0
    return round(sum(_cpu_samples) / len(_cpu_samples), 1)


def host_resources() -> HostResources:
    s = get_settings()
    vm = psutil.virtual_memory()
    du = psutil.disk_usage(str(s.data_dir.resolve()))
    try:
        load = os.getloadavg()[0]
    except OSError:
        load = 0.0
    return HostResources(
        cpu_count=psutil.cpu_count() or 1,
        cpu_percent=cpu_percent_avg(),
        ram_total_mb=vm.total // 2**20,
        ram_available_mb=vm.available // 2**20,
        disk_total_gb=round(du.total / 2**30, 1),
        disk_free_gb=round(du.free / 2**30, 1),
        load_avg_1m=round(load, 2),
    )


def committed(running: list[tuple[int, float]]) -> tuple[int, float]:
    """Çalışan cihazların ayrılmış RAM (MB, ek yük dahil) ve CPU toplamı."""
    s = get_settings()
    ram = sum(r + s.per_device_overhead_mb for r, _ in running)
    cpu = sum(c for _, c in running)
    return ram, cpu


def estimate_max_concurrent(res: HostResources, ram_mb: int = 2048, cpus: float = 1.0) -> int:
    s = get_settings()
    usable_ram = max(0, res.ram_total_mb - s.reserve_ram_mb)
    usable_cpu = res.cpu_count * (1 - s.reserve_cpu_percent / 100)
    by_ram = usable_ram // (ram_mb + s.per_device_overhead_mb)
    # CPU, RAM'e göre bir miktar aşırı ayrılabilir (Android çoğu zaman boşta). 2x aşım sınırı.
    by_cpu = int((usable_cpu * 2) // max(cpus, 0.25))
    by_disk = int(res.disk_free_gb // s.min_free_disk_gb_per_device)
    n = max(0, min(by_ram, by_cpu, by_disk))
    if s.max_running_devices:
        n = min(n, s.max_running_devices)
    return int(n)


def can_start(ram_mb: int, cpus: float, running: list[tuple[int, float]], res: HostResources | None = None) -> CapacityDecision:
    s = get_settings()
    res = res or host_resources()
    c_ram, c_cpu = committed(running)
    need_ram = ram_mb + s.per_device_overhead_mb
    usable_cpu = res.cpu_count * (1 - s.reserve_cpu_percent / 100) * 2
    # Gerçekte boş RAM ile ayrılmış RAM'in en kötüsünü kullan
    free_by_commit = res.ram_total_mb - s.reserve_ram_mb - c_ram
    free_real = res.ram_available_mb - s.reserve_ram_mb
    avail_ram = min(free_by_commit, free_real)
    avail_cpu = usable_cpu - c_cpu
    est = estimate_max_concurrent(res, ram_mb, cpus)

    def deny(msg: str) -> CapacityDecision:
        return CapacityDecision(False, msg, need_ram, max(0, avail_ram), cpus, round(max(0.0, avail_cpu), 2), est)

    if s.max_running_devices and len(running) >= s.max_running_devices:
        return deny(f"Yapılandırılmış eşzamanlı cihaz sınırına ulaşıldı ({s.max_running_devices}).")
    if need_ram > avail_ram:
        return deny(f"Yetersiz RAM: bu cihaz için {need_ram} MB gerekli, güvenle kullanılabilir {max(0, avail_ram)} MB var "
                    f"(ana sisteme {s.reserve_ram_mb} MB ayrıldı).")
    if cpus > avail_cpu:
        return deny(f"Yetersiz CPU: {cpus} çekirdek gerekli, ayrılabilir {round(max(0.0, avail_cpu), 2)} çekirdek kaldı.")
    if res.disk_free_gb < s.min_free_disk_gb_per_device:
        return deny(f"Yetersiz disk: en az {s.min_free_disk_gb_per_device} GB boş alan gerekli, {res.disk_free_gb} GB var.")
    if res.cpu_percent > 92:
        return deny(f"Sunucu CPU kullanımı son 10 sn ortalamasında çok yüksek (%{res.cpu_percent}). "
                    "Önyüklenen cihazlar bitince tekrar deneyin.")
    return CapacityDecision(True, "Kaynak yeterli.", need_ram, avail_ram, cpus, round(avail_cpu, 2), est)


def to_dict(x) -> dict:  # noqa: ANN001
    return asdict(x)
