"""APK yükleme doğrulaması ve risk değerlendirmesi.

Not: Bu bir antivirüs DEĞİLDİR. APK'lar zaten izole Redroid konteynerlerinde çalışır.
Burada yalnızca dosya doğrulaması ve riskli izin/özellik işaretlemesi yapılır.
"""
from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

RISKY_PERMISSIONS = {
    "android.permission.SEND_SMS": "SMS gönderebilir",
    "android.permission.READ_SMS": "SMS okuyabilir",
    "android.permission.RECEIVE_SMS": "SMS alabilir",
    "android.permission.CALL_PHONE": "Telefon araması yapabilir",
    "android.permission.READ_CONTACTS": "Rehberi okuyabilir",
    "android.permission.READ_CALL_LOG": "Arama kaydını okuyabilir",
    "android.permission.RECORD_AUDIO": "Mikrofon kaydı yapabilir",
    "android.permission.CAMERA": "Kamera kullanabilir",
    "android.permission.ACCESS_FINE_LOCATION": "Hassas konum isteyebilir",
    "android.permission.BIND_ACCESSIBILITY_SERVICE": "Erişilebilirlik servisi (ekran okuma/kontrol)",
    "android.permission.SYSTEM_ALERT_WINDOW": "Diğer uygulamaların üzerine çizebilir",
    "android.permission.REQUEST_INSTALL_PACKAGES": "Başka APK kurmak isteyebilir",
    "android.permission.BIND_DEVICE_ADMIN": "Cihaz yöneticisi olmak isteyebilir",
    "android.permission.QUERY_ALL_PACKAGES": "Tüm uygulamaları listeleyebilir",
}


class ApkValidationError(ValueError):
    pass


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_apk_file(path: Path, max_mb: int) -> None:
    size = path.stat().st_size
    if size == 0:
        raise ApkValidationError("Dosya boş.")
    if size > max_mb * 2**20:
        raise ApkValidationError(f"Dosya çok büyük (en fazla {max_mb} MB).")
    with path.open("rb") as f:
        if f.read(4) != b"PK\x03\x04":
            raise ApkValidationError("Bu dosya geçerli bir APK (ZIP) değil.")
    try:
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
            if "AndroidManifest.xml" not in names:
                raise ApkValidationError("APK içinde AndroidManifest.xml yok.")
            if not any(n.startswith("classes") and n.endswith(".dex") for n in names):
                raise ApkValidationError("APK içinde çalıştırılabilir kod (classes.dex) yok.")
            for n in names:
                if n.startswith("/") or ".." in Path(n).parts:
                    raise ApkValidationError("APK içinde güvensiz dosya yolu var.")
            total = sum(i.file_size for i in z.infolist())
            if total > 4 * 2**30:
                raise ApkValidationError("APK açıldığında aşırı büyük (zip bombası şüphesi).")
    except zipfile.BadZipFile:
        raise ApkValidationError("APK dosyası bozuk.")


def inspect_apk(path: Path) -> dict:
    info: dict = {"package_name": "", "version_name": "", "min_sdk": "", "launch_activity": "",
                  "permissions": [], "risk_notes": []}
    try:
        from pyaxmlparser import APK  # noqa: PLC0415

        a = APK(str(path))
        info["package_name"] = a.package or ""
        info["version_name"] = a.version_name or ""
        info["min_sdk"] = str(a.get_min_sdk_version() or "")
        info["launch_activity"] = a.get_main_activity() or ""
        info["permissions"] = sorted(set(a.get_permissions() or []))
    except Exception as e:  # noqa: BLE001
        info["risk_notes"].append(f"Manifest çözümlenemedi: {e.__class__.__name__}")
    for p in info["permissions"]:
        if p in RISKY_PERMISSIONS:
            info["risk_notes"].append(f"{p.rsplit('.', 1)[-1]}: {RISKY_PERMISSIONS[p]}")
    try:
        with zipfile.ZipFile(path) as z:
            if any(n.startswith("lib/") and n.endswith(".so") for n in z.namelist()):
                abis = sorted({n.split("/")[1] for n in z.namelist() if n.startswith("lib/") and n.count("/") >= 2})
                info["risk_notes"].append(f"Yerel (native) kod içeriyor: {', '.join(abis)}")
                info["native_abis"] = abis
                if not any(a.startswith("x86") for a in abis):
                    info["risk_notes"].append(
                        "Yalnızca ARM kodu var: x86_64 sunucuda kurulum için 'native bridge' (libndk) gerekir; "
                        "ARM64 sunucuda doğrudan çalışır. Bkz. docs/BILINEN-EKSIKLER.md")
    except zipfile.BadZipFile:
        pass
    return info
