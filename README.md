# BY-HKN Virtual Device Lab

Kendi bilgisayarınızda veya Linux sunucunuzda **gerçek Android sanal cihazları** (Redroid konteynerleri) oluşturan, başlatan, ekranlarını tek panelde gösteren ve uygulama/oyun testi yapan açık kaynak bir Android test laboratuvarı.

Fiziksel telefon gerekmez. Ücretli API veya bulut zorunluluğu yoktur.

> **Dürüst durum özeti:** Kod, API, panel ve testler çalışır durumdadır. Gerçek Android önyüklemesi, **binder çekirdek desteği olan** bir Linux sunucuda `scripts/verify-real-device.sh` ile doğrulanmalıdır. Bu sürümün geliştirildiği ortamda binder olmadığı için gerçek cihaz önyüklemesi **burada test edilemedi**. Ayrıntılar: [docs/TEST-RAPORU.md](docs/TEST-RAPORU.md) ve [docs/BILINEN-EKSIKLER.md](docs/BILINEN-EKSIKLER.md).

---

## Ne yapar?

| Bölüm | Özellikler |
|---|---|
| **Genel Bakış** | Toplam profil, çalışan / kapalı / hatalı cihaz, CPU-RAM-Disk kullanımı, sunucu durumu |
| **Sanal Cihazlar** | Tek tek veya toplu (100, 200, 500…) profil oluşturma; Android 11–15; çözünürlük, RAM, CPU sınırı; başlat/durdur/yeniden başlat/sil; gruplama; toplu işlem; müşteriye ayırma |
| **Kapasite koruması** | Kaynak yetmiyorsa başlatmayı **güvenle reddeder**; tahmini kapasite ve **gerçek kapasite testi** |
| **Canlı Ekranlar** | Izgara görünümü (düşük çözünürlük), tek cihazı büyütme, dokunma/kaydırma/klavye, ekran görüntüsü, ekran kaydı, logcat. Akış sayısı ve kare hızı yüke göre otomatik düşer |
| **APK & Test Merkezi** | APK yükleme (doğrulamalı), kur/kaldır/başlat, test senaryoları, çok cihazlı uyumluluk testi (farklı Android sürümü/çözünürlük), çökme/ANR tespiti, logcat, ekran görüntüleri |
| **Müşteri & Raporlar** | Müşteri kayıtları, projeler, iş takibi, hata kayıtları (önem derecesi), **gerçek test kayıtlarından** PDF rapor |
| **Güvenlik** | Yönetici girişi, bcrypt parola, iptal edilebilir oturumlar, giriş kilidi, API yetkilendirmesi, işlem kayıtları, ADB portu dışarı açılmaz, müşteri verisi ayrımı |

### Önemli: 100 profil ≠ 100 çalışan cihaz
Profil oluşturmak kaynak harcamaz. Her **çalışan** Android cihaz yaklaşık 1,5–2,5 GB RAM ve önyükleme sırasında yoğun CPU kullanır. Sistem; sunucuya ayrılan pay (varsayılan 2 GB RAM, %15 CPU) korunarak kaç cihazın çalışabileceğini hesaplar ve fazlasını başlatmaz. Gerçek sayıyı **Sistem & Kapasite → Gerçek kapasite testi** ile ölçün. Bkz. [docs/DONANIM.md](docs/DONANIM.md).

---

## Windows 10/11: yerel Android Emulator (deneysel hazırlık)

Windows'ta WSL2 çekirdeğine Binder eklemek Docker Desktop'ı bozabildiğinden, Windows için ayrı bir Google Android Emulator kurulum betiği eklendi. Bu yöntem WSL çekirdeğini veya Docker ayarlarını değiştirmez.

Yönetici PowerShell'i açıp depo klasöründe çalıştırın:

```powershell
Set-ExecutionPolicy -Scope Process Bypass -Force
.\scripts\setup-windows-emulator.ps1
```

İlk çalıştırmada Android Studio kurulumu başlatılır. Android Studio ilk açılışında standart Android SDK kurulumunu tamamlayın; gerekirse betiği tekrar çalıştırın. Betik Android 15 (API 35) x86_64 AVD oluşturup emülatörü açar.

**Önemli sınır:** Bu Windows betiği Google'ın yerel Android sanal cihazını açar ve ADB ile görünmesini sağlar. Mevcut web panelinin Redroid cihaz yaşam döngüsüne henüz bağlanmış değildir; paneldeki cihaz başlat/durdur düğmelerinin bu AVD'yi yönettiği iddia edilmez. Windows-host köprüsü ayrı geliştirme işidir.

---

## Hızlı başlangıç (Linux sunucu)

```bash
git clone https://github.com/hknkaradogan-cpu/by-hkn-virtual-device-lab.git
cd by-hkn-virtual-device-lab
sudo ./scripts/install-binder.sh     # Android çekirdek desteği (Ubuntu/Debian)
./scripts/check-host.sh              # Uyumluluk kontrolü
./scripts/start.sh                   # TEK KOMUTLA BAŞLAT
```

Panel: **http://localhost:8080** — ilk giriş parolası `data/initial-admin-password.txt` dosyasındadır.

Durdurmak için: `./scripts/stop.sh`

Gerçek cihaz doğrulaması (önerilir):
```bash
BYHKN_PASS='panel-parolaniz' ./scripts/verify-real-device.sh
```

## Kurulum rehberleri

- 🪟 [Windows 11 kurulumu](docs/WINDOWS11.md) — başlangıç seviyesi, adım adım
- 🐧 [WSL2 kurulumu ve Android çekirdeği](docs/WSL2.md)
- 🖥️ [Linux sunucu kurulumu](docs/LINUX.md)
- 🛠️ [Sorun giderme](docs/SORUN-GIDERME.md)
- 🧱 [Mimari](docs/MIMARI.md)
- 💻 [Donanım gereksinimleri ve kapasite](docs/DONANIM.md)
- 🔐 [Güvenlik](docs/GUVENLIK.md)
- ✅ [Test raporu](docs/TEST-RAPORU.md)
- ⚠️ [Bilinen eksikler](docs/BILINEN-EKSIKLER.md)

## Teknolojiler

Linux · Docker · Docker Compose · [Redroid](https://github.com/remote-android/redroid-doc) · ADB · Python FastAPI · SQLAlchemy (SQLite; PostgreSQL desteği) · React + TypeScript (Vite) · WebSocket · Nginx · ReportLab (PDF). Tümü ücretsiz ve açık kaynak.

## Geliştirici notları

```bash
# Backend (simülasyon modunda — gerçek Android YOK, her şey 'SİMÜLASYON' olarak işaretlenir)
cd backend && pip install -r requirements-dev.txt
BYHKN_RUNTIME=simulated uvicorn app.main:app --reload
pytest -q

# Panel
cd frontend && npm install && npm run dev   # http://localhost:5173 (API'yi 8000'e yönlendirir)
```

> Simülasyon modu yalnızca geliştirme içindir. Panelde, ekranlarda, test sonuçlarında ve PDF raporlarda açıkça **SİMÜLASYON** yazar ve başarı oranına katılmaz.

## Yol haritası

1. [x] Panel ve API iskeleti
2. [x] Kalıcı veritabanı ve kimlik doğrulama
3. [x] Android host ön kontrolü ve Redroid entegrasyonu
4. [x] Cihaz başlat/durdur ve ADB yaşam döngüsü
5. [x] Ekran görüntüsü ve canlı yayın
6. [x] APK yükleme, kurma ve test senaryoları
7. [x] Logcat, hata sınıflandırma ve raporlama
8. [x] Kaynak izleme, eşzamanlılık sınırları ve kapasite testi
9. [ ] Binder destekli sunucuda gerçek önyükleme doğrulaması (`verify-real-device.sh`) — **kullanıcı ortamında yapılacak**
10. [ ] scrcpy/H.264 ile yüksek FPS akış, ARM native bridge, çoklu sunucu (bkz. bilinen eksikler)

---
**BY-HKN** · Açık kaynak · Kendi sunucunuzda çalışır
