# BY-HKN — Mimari

```
 Tarayıcı (PC / telefon)
        │  HTTP + WebSocket
        ▼
 ┌──────────────┐   iç ağ    ┌───────────────────────────┐
 │ byhkn-web    │──────────▶│ byhkn-api (FastAPI)        │
 │ Nginx + React│  /api /ws  │ • Kimlik / oturum / kayıt │
 └──────────────┘            │ • Kapasite planlayıcı     │
   127.0.0.1:8080            │ • Cihaz yaşam döngüsü     │
                             │ • ADB, test yürütücü      │
                             │ • PDF rapor               │
                             │ SQLite (data/byhkn.db)    │
                             └─────────┬─────────────────┘
                     docker.sock       │  ADB :5555 (yalnızca iç ağ)
                                       ▼
                 ┌──────────── byhkn-devices ağı ─────────────┐
                 │ byhkn-dev-1  byhkn-dev-2  …  byhkn-dev-N    │
                 │ (Redroid, her biri RAM/CPU sınırlı,         │
                 │  ayrı /data birimi)                         │
                 └─────────────────────────────────────────────┘
```

## Bileşenler

| Katman | Dosya | Görev |
|---|---|---|
| Yapılandırma | `backend/app/config.py` | `BYHKN_*` ortam değişkenleri |
| Veritabanı | `backend/app/models.py`, `db.py` | Kullanıcı, oturum, cihaz, grup, müşteri, proje, görev, APK, senaryo, test çalıştırma, hata, kapasite testi, işlem kaydı |
| Güvenlik | `security.py`, `audit.py` | bcrypt, JWT + veritabanında iptal edilebilir oturum (jti), giriş kilidi, işlem kaydı |
| Uyumluluk | `services/hostcheck.py` | Binder, Docker, ADB, mimari, cgroup kontrolü. Bilinmeyen = başarısız |
| Kapasite | `services/capacity.py` | RAM/CPU/disk hesabı, 10 sn CPU ortalaması, güvenli ret |
| Çalışma zamanı | `services/runtime.py` | `RedroidRuntime` (gerçek) ve `SimulatedRuntime` (yalnızca geliştirme) |
| Cihaz yönetimi | `services/devices.py` | Başlat → konteyner → ADB bağlan → `sys.boot_completed=1` bekle; durum uzlaştırma |
| ADB | `services/adb.py` | Argüman listesiyle güvenli komutlar, paket adı doğrulama, çökme/ANR tespiti |
| Test | `services/testrunner.py` | Senaryo adımları, logcat, ekran görüntüleri, otomatik hata kaydı |
| Rapor | `services/report.py` | Gerçek kayıtlardan PDF; simülasyon kayıtlarını ayırır |
| Akış | `routers/ws.py` | Olay yayını ve uyarlanabilir ekran akışı (JPEG kareler) |
| Panel | `frontend/src` | React + TypeScript, 8 sayfa, tamamen Türkçe |

## Cihaz yaşam döngüsü
```
stopped ──start──▶ starting ──konteyner──▶ booting ──boot_completed──▶ running
   ▲                  │                       │                         │
   │                  └────── hata ───────────┴────────▶ error ◀────────┘ (konteyner düştü)
   └──────────── stopping ◀──────────── stop ───────────────────────────┘
```
- Önyükleme havuzu en fazla **3 eşzamanlı** önyükleme yapar (önyükleme en yoğun andır).
- Her 15 sn'de bir konteyner durumları veritabanıyla uzlaştırılır.
- Sunucu yeniden başlarsa yarıda kalan işlemler `error` olarak işaretlenir.

## Redroid konteyner parametreleri
`--privileged`, `mem_limit = RAM + 256 MB`, `nano_cpus = CPU`, `/data` için cihaz başına Docker birimi, `androidboot.redroid_width/height/dpi`, `use_memfd=1`, `gpu_mode=guest`. **Port yayınlanmaz.**

## Neden ekran akışı `screencap`?
Bağımlılıksız, her Android sürümünde çalışır ve kare başına maliyeti öngörülebilirdir; 100 cihazlı ızgarada düşük FPS zaten istenen davranıştır. Yüksek FPS için scrcpy/H.264 bir sonraki adımdır (bilinen eksikler).

## Veri izolasyonu
- APK'lar `data/apks/musteri-<id>/` altında müşteri başına saklanır.
- Projeler, senaryolar, test kayıtları ve hata kayıtları müşteri → proje zinciriyle bağlıdır; başka müşteriye taşınamaz.
- Bir cihaz müşteriye ayrılabilir; atama değişince cihazın `/data` birimi **silinir**. Başka müşteriye ayrılmış cihaza APK kurulamaz/test çalıştırılamaz.
