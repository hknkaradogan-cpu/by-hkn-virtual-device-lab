"""Android sanallaştırma çalışma zamanları.

- RedroidRuntime: Docker üzerinde gerçek Android (Redroid) konteynerleri. ÜRETİM.
- SimulatedRuntime: yalnızca geliştirme/test. Gerçek Android ÇALIŞTIRMAZ; her çıktısı
  'SİMÜLASYON' olarak işaretlenir ve raporlarda gerçek test sonucu gibi gösterilmez.
"""
from __future__ import annotations

import io
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from ..config import get_settings
from .adb import Adb, AdbError


@dataclass
class DeviceSpec:
    id: int
    name: str
    android_version: str
    width: int
    height: int
    dpi: int
    ram_mb: int
    cpus: float


class Runtime(Protocol):
    simulated: bool

    def start(self, spec: DeviceSpec) -> tuple[str, str]: ...  # (container_id, adb_serial)
    def stop(self, spec: DeviceSpec) -> None: ...
    def remove(self, spec: DeviceSpec, wipe_data: bool = True) -> None: ...
    def state(self, spec: DeviceSpec) -> str: ...  # running, exited, missing
    def adb(self, serial: str): ...  # Adb benzeri nesne
    def connect_adb(self, serial: str) -> bool: ...
    def logs_tail(self, spec: DeviceSpec, lines: int = 40) -> str: ...
    def wipe_data(self, spec: DeviceSpec) -> None: ...


# --------------------------------------------------------------------------- Redroid
class RedroidRuntime:
    simulated = False

    def __init__(self, client=None):  # noqa: ANN001
        self._client = client
        self.s = get_settings()

    @property
    def client(self):  # noqa: ANN201
        if self._client is None:
            import docker  # noqa: PLC0415

            self._client = docker.from_env(timeout=60)
        return self._client

    def name(self, spec: DeviceSpec) -> str:
        return f"{self.s.container_prefix}{spec.id}"

    def volume(self, spec: DeviceSpec) -> str:
        return f"{self.s.container_prefix}{spec.id}-data"

    def image(self, version: str) -> str:
        if version not in self.s.android_version_list:
            raise ValueError(f"Desteklenmeyen Android sürümü: {version}")
        return self.s.redroid_image_template.format(version=version)

    def ensure_network(self) -> None:
        from docker.errors import NotFound  # noqa: PLC0415

        try:
            self.client.networks.get(self.s.docker_network)
        except NotFound:
            self.client.networks.create(self.s.docker_network, driver="bridge", labels={"byhkn": "1"})

    def ensure_image(self, image: str) -> None:
        from docker.errors import ImageNotFound  # noqa: PLC0415

        try:
            self.client.images.get(image)
        except ImageNotFound:
            repo, tag = image.rsplit(":", 1)
            self.client.images.pull(repo, tag=tag)

    def container_kwargs(self, spec: DeviceSpec) -> dict:
        """Güvenlik notu: ports= YOK. ADB yalnızca iç Docker ağında erişilebilir."""
        return dict(
            image=self.image(spec.android_version),
            name=self.name(spec),
            command=[
                f"androidboot.redroid_width={spec.width}",
                f"androidboot.redroid_height={spec.height}",
                f"androidboot.redroid_dpi={spec.dpi}",
                "androidboot.redroid_fps=30",
                "androidboot.redroid_gpu_mode=guest",
                "androidboot.use_memfd=1",
            ],
            privileged=True,  # Redroid binder ve cihaz düğümleri için gerektirir
            detach=True,
            network=self.s.docker_network,
            mem_limit=f"{spec.ram_mb + 256}m",
            memswap_limit=f"{spec.ram_mb + 256}m",
            nano_cpus=int(spec.cpus * 1e9),
            volumes={self.volume(spec): {"bind": "/data", "mode": "rw"}},
            labels={"byhkn.device_id": str(spec.id), "byhkn.name": spec.name},
            restart_policy={"Name": "no"},
            hostname=f"byhkn-{spec.id}",
        )

    def _get(self, spec: DeviceSpec):  # noqa: ANN202
        from docker.errors import NotFound  # noqa: PLC0415

        try:
            return self.client.containers.get(self.name(spec))
        except NotFound:
            return None

    def start(self, spec: DeviceSpec) -> tuple[str, str]:
        self.ensure_network()
        c = self._get(spec)
        if c is None:
            kw = self.container_kwargs(spec)
            self.ensure_image(kw["image"])
            c = self.client.containers.run(**kw)
        elif c.status != "running":
            c.start()
        for _ in range(30):
            c.reload()
            ip = c.attrs.get("NetworkSettings", {}).get("Networks", {}).get(self.s.docker_network, {}).get("IPAddress")
            if ip:
                return c.id, f"{ip}:5555"
            if c.status in ("exited", "dead"):
                break
            time.sleep(1)
        raise RuntimeError("Konteyner başladı ama IP adresi alınamadı veya hemen kapandı: " + self.logs_tail(spec, 15))

    def stop(self, spec: DeviceSpec) -> None:
        c = self._get(spec)
        if c is not None and c.status == "running":
            c.stop(timeout=20)

    def remove(self, spec: DeviceSpec, wipe_data: bool = True) -> None:
        c = self._get(spec)
        if c is not None:
            c.remove(force=True)
        if wipe_data:
            self.wipe_data(spec)

    def wipe_data(self, spec: DeviceSpec) -> None:
        from docker.errors import NotFound  # noqa: PLC0415

        c = self._get(spec)
        if c is not None:
            c.remove(force=True)
        try:
            self.client.volumes.get(self.volume(spec)).remove(force=True)
        except NotFound:
            pass

    def state(self, spec: DeviceSpec) -> str:
        c = self._get(spec)
        if c is None:
            return "missing"
        return "running" if c.status == "running" else "exited"

    def logs_tail(self, spec: DeviceSpec, lines: int = 40) -> str:
        c = self._get(spec)
        if c is None:
            return ""
        try:
            return c.logs(tail=lines).decode(errors="replace")
        except Exception:  # noqa: BLE001
            return ""

    def adb(self, serial: str) -> Adb:
        return Adb(serial)

    def connect_adb(self, serial: str) -> bool:
        return Adb.connect(serial)


# --------------------------------------------------------------------------- Simülasyon
class FakeAdb:
    """Gerçek ADB'yi taklit eder. Görüntüler üzerinde büyük 'SİMÜLASYON' yazısı bulunur."""

    def __init__(self, serial: str, spec: DeviceSpec | None):
        self.serial = serial
        self.spec = spec
        self._installed: set[str] = SimulatedRuntime.installed.setdefault(serial, set())
        self._log: list[str] = SimulatedRuntime.logs.setdefault(serial, [])

    def boot_completed(self) -> bool:
        return True

    def screencap_png(self) -> bytes:
        from PIL import Image, ImageDraw  # noqa: PLC0415

        w, h = (self.spec.width, self.spec.height) if self.spec else (720, 1280)
        img = Image.new("RGB", (w, h), (8, 14, 40))
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, w, int(h * 0.06)], fill=(0, 0, 0))
        d.text((10, 10), time.strftime("%H:%M:%S"), fill=(255, 255, 255))
        for i in range(0, h, 40):
            d.line([(0, i), (w, i)], fill=(14, 24, 60))
        d.text((w // 2 - 60, h // 2 - 30), "SIMULASYON", fill=(30, 144, 255))
        d.text((w // 2 - 80, h // 2), "Gercek Android degil", fill=(255, 255, 255))
        if self.spec:
            d.text((20, h - 40), f"{self.spec.name}  Android {self.spec.android_version}", fill=(180, 190, 220))
        buf = io.BytesIO()
        img.save(buf, "PNG")
        return buf.getvalue()

    def tap(self, x: int, y: int) -> None:
        self._log.append(f"I/Input: tap {x} {y}")

    def swipe(self, *a) -> None:  # noqa: ANN002
        self._log.append(f"I/Input: swipe {a}")

    def text(self, v: str) -> None:
        self._log.append(f"I/Input: text {v}")

    def keyevent(self, k) -> None:  # noqa: ANN001
        self._log.append(f"I/Input: key {k}")

    def install(self, apk: Path) -> str:
        from .apk import inspect_apk  # noqa: PLC0415

        info = inspect_apk(apk)
        if info.get("package_name"):
            self._installed.add(info["package_name"])
        return "Success (SİMÜLASYON)"

    def uninstall(self, pkg: str) -> str:
        self._installed.discard(pkg)
        return "Success (SİMÜLASYON)"

    def packages(self, third_party: bool = True) -> list[str]:
        return sorted(self._installed)

    def launch(self, pkg: str, activity: str = "") -> str:
        if pkg not in self._installed:
            raise AdbError(f"Paket kurulu değil: {pkg}")
        self._log.append(f"I/ActivityManager: Start proc {pkg} (SİMÜLASYON)")
        return "Status: ok (SİMÜLASYON)"

    def force_stop(self, pkg: str) -> None:
        pass

    def pidof(self, pkg: str) -> str:
        return "1234" if pkg in self._installed else ""

    def monkey(self, pkg: str, events: int = 200, seed: int = 42) -> str:
        return f"Events injected: {events} (SİMÜLASYON)"

    def logcat_clear(self) -> None:
        self._log.clear()

    def logcat_dump(self) -> str:
        return "\n".join(["--------- SİMÜLASYON LOGCAT (gerçek cihaz değil) ---------", *self._log])

    def ui_dump(self) -> str:
        return '<hierarchy><node text="SİMÜLASYON" bounds="[0,0][100,100]"/></hierarchy>'

    def screenrecord(self, seconds: int, dest: Path) -> Path:
        raise AdbError("Simülasyon modunda ekran kaydı yapılamaz.")

    def getprop(self, name: str) -> str:
        return "simulated"


class SimulatedRuntime:
    simulated = True
    installed: dict[str, set[str]] = {}
    logs: dict[str, list[str]] = {}
    _state: dict[int, str] = {}
    _specs: dict[str, DeviceSpec] = {}
    _lock = threading.Lock()

    def __init__(self, boot_delay: float = 1.0):
        self.boot_delay = boot_delay

    def start(self, spec: DeviceSpec) -> tuple[str, str]:
        time.sleep(self.boot_delay)
        serial = f"sim-{spec.id}"
        with self._lock:
            self._state[spec.id] = "running"
            self._specs[serial] = spec
        return f"sim-container-{spec.id}", serial

    def stop(self, spec: DeviceSpec) -> None:
        with self._lock:
            self._state[spec.id] = "exited"

    def remove(self, spec: DeviceSpec, wipe_data: bool = True) -> None:
        with self._lock:
            self._state.pop(spec.id, None)
        if wipe_data:
            self.wipe_data(spec)

    def wipe_data(self, spec: DeviceSpec) -> None:
        self.installed.pop(f"sim-{spec.id}", None)
        self.logs.pop(f"sim-{spec.id}", None)

    def state(self, spec: DeviceSpec) -> str:
        return self._state.get(spec.id, "missing")

    def logs_tail(self, spec: DeviceSpec, lines: int = 40) -> str:
        return "SİMÜLASYON"

    def adb(self, serial: str) -> FakeAdb:
        return FakeAdb(serial, self._specs.get(serial))

    def connect_adb(self, serial: str) -> bool:
        return True


_runtime: Runtime | None = None


def get_runtime() -> Runtime:
    global _runtime
    if _runtime is None:
        _runtime = SimulatedRuntime() if get_settings().is_simulated else RedroidRuntime()
    return _runtime


def set_runtime(rt: Runtime | None) -> None:
    global _runtime
    _runtime = rt
