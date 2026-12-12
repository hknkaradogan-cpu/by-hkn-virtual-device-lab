# BY-HKN — Test Raporu

**Tarih:** 12.12.2026 · **Sürüm:** 1.0.0
**Test ortamı:** Linux 6.18 (bulut geliştirme sanal makinesi), 2 CPU çekirdeği, 8 GB RAM, Python 3.13, Node 22

## Özet

| Kontrol | Sonuç | Açıklama |
|---|---|---|
| Backend birim + API testleri | ✅ **39/39 geçti** (13.12.2026) | `cd backend && pytest -q` |
| Kod kalite kontrolü (ruff E/F/W) | ✅ Temiz | |
| Panel TypeScript + üretim derlemesi | ✅ Hatasız | `npm run build` |
| Panel uçtan uca tarayıcı testi | ✅ Geçti (simülasyon modunda) | Ayrıntı aşağıda |
| `docker compose config` | ✅ Geçerli | |
| Kabuk betikleri sözdizimi | ✅ Geçerli | `bash -n scripts/*.sh` |
| Uyumluluk kontrolü (`check-host.sh`) | ✅ Doğru çalıştı | Ortamda binder olmadığını **doğru tespit etti** ve başarısız döndü |
| Docker imajı derleme | ✅ Geçti (13.12.2026, gerçek makine) | `docker compose up -d --build` |
| **Gerçek Android (Redroid) önyüklemesi** | ✅ **Geçti** (13.12.2026) | `verify-real-device.sh`: Android 13, 76 sn, ekran görüntüsü + ADB. Ayrıntı: "Gerçek donanım doğrulaması" |
| **Gerçek kapasite testi** | ✅ **Geçti** (13.12.2026) | 3 eşzamanlı cihaz kararlı; 4. cihaz RAM koruması ile reddedildi |

> **Simülasyon ≠ gerçek cihaz.** Aşağıdaki API ve panel testleri `BYHKN_RUNTIME=simulated` ile çalıştı. Bu, iş mantığını (yetki, kapasite, izolasyon, test akışı, rapor) doğrular; Android'in gerçekten açıldığını **doğrulamaz**. Gerçek doğrulama binder destekli sunucuda `scripts/verify-real-device.sh` ile yapılmalıdır.

## Backend testleri (37)

**Kimlik ve güvenlik (7):** girişsiz erişim reddi · 5 hatalı denemeden sonra kilit (doğru parola bile 429) · çıkışta oturum iptali · bcrypt saklama · zayıf parola reddi · işlem kaydı · sahte belirteç reddi

**Cihazlar (10):** 120 profil oluşturma (0 MB kaynak ayrılır) · geçersiz Android sürümü reddi · başlat → ekran görüntüsü (PNG) → dokunma → durdur → sil · çalışırken silme/donanım değişikliği reddi · **yetersiz RAM'de başlatma reddi** · toplu başlatmada kaynak bitince durma (5 istekten 2'si başladı) · **uyumsuz sunucuda gerçek modda başlatma reddi (412)** · gruplar · WebSocket ekran akışı (JPEG) · belirteçsiz WebSocket reddi

**APK ve test (10):** APK olmayan dosya reddi · `classes.dex` olmayan APK reddi · müşteri başına klasör · kur/başlat/kaldır + komut enjeksiyonu denemesi reddi (`; rm -rf /`) · test kaydı yokken rapor reddi · simülasyon testinin "SİMÜLASYON" işaretlenmesi + PDF · başarısız adımın başarısız raporlanması (sahte başarı yok) · geçersiz senaryo reddi · **müşteri izolasyonu** (başka müşteriye ayrılmış cihaza kurulum 403, test 409, çapraz proje 400) · hata/görev kayıtları

**Birim (10):** logcat çökme/ANR tespiti · paket adı doğrulama · kapasite formülü (64 GB/16 çekirdek → 26 cihaz) · uyarlanabilir akış parametreleri · **Redroid konteynerinde yayınlanan port olmaması** · uyumluluk kontrolünün sahte başarı vermemesi · UI metin bulucu · senaryo doğrulama · `binderfs` + boş aygıt listesi → başarısız · yalnızca-ARM APK uyarısı

## Panel uçtan uca testi (Chromium, simülasyon)

| Adım | Sonuç |
|---|---|
| Hatalı parola ile giriş | ✅ "Kullanıcı adı veya parola hatalı." |
| Doğru parola ile giriş | ✅ Genel Bakış açıldı |
| 120 cihaz profili tek seferde | ✅ "120 profil oluşturuldu" |
| 3 cihazı toplu başlatma (8 GB RAM'li ortam) | ✅ 2 başladı, 3.'sü **reddedildi**: "Yetersiz RAM: bu cihaz için 2398 MB gerekli, güvenle kullanılabilir 1179 MB var" |
| Canlı ekran ızgarası | ✅ Kareler geldi |
| Cihazı büyütme, dokunma, Ana ekran tuşu | ✅ |
| Müşteri + proje oluşturma | ✅ |
| Test olmadan PDF rapor | ✅ Reddedildi: "Rapor yalnızca gerçek test kayıtlarından üretilir" |
| APK yükleme (yapısal olarak geçerli, manifest'i çözümlenemeyen test dosyası) | ✅ Yüklendi, risk notu eklendi |
| Bu APK ile otomatik test | ✅ **BAŞARISIZ** raporlandı (paket adı bilinmediği için "başlat" adımı başarısız) — sahte başarı üretilmedi |
| Test ayrıntısı (adımlar, logcat) | ✅ |
| PDF rapor (Türkçe karakterler, saat dilimi, SİMÜLASYON uyarısı) | ✅ Görsel olarak kontrol edildi |
| Sistem & Kapasite: uyumluluk listesi | ✅ Binder ✗, ADB ✗ (yerel), Docker ✗ — doğru |
| İşlem kayıtları | ✅ |
| Mobil görünüm (390 px) + menü | ✅ |

## Geliştirme sırasında bulunan ve düzeltilen hatalar
1. Anlık CPU ölçümü (%100 sıçrama) başlatmayı gereksiz reddediyordu → 10 sn ortalamaya geçildi.
2. WebSocket belirteci URL'de olduğu için sunucu kayıtlarına düşüyordu → ilk mesajla gönderiliyor.
3. PDF raporda saat UTC görünüyordu ve tablo başlıkları taşıyordu → `Europe/Istanbul` + düzen düzeltildi.
4. Yalnızca binderfs olan (boş aygıt listeli) çekirdekler "uyumlu" sayılabiliyordu → başarısız sayılıyor.
5. Panel harici yazı tipi sunucusuna istek atıyordu → kaldırıldı (çevrimdışı çalışır).

## Sizin sunucunuzda yapılacak doğrulama
```bash
./scripts/check-host.sh                                   # ✓ görmelisiniz
./scripts/start.sh
BYHKN_PASS='parolaniz' ./scripts/verify-real-device.sh    # "SONUÇ: GERÇEK Android cihazı başlatıldı" görmelisiniz
```
Ardından panelden **Gerçek kapasite testi** çalıştırıp sonucu bu dosyaya ekleyin:

| Sunucu | Android | Cihaz RAM/CPU | Kararlı eşzamanlı cihaz | Ort. açılış |
|---|---|---|---|---|
| HP ProDesk 600 G1 SFF · i5-4590 (4 çekirdek) · 16 GB RAM (WSL'e 10 GB) · Windows 10 Pro 22H2 + WSL2, çekirdek `6.18.40.1-byhkn-android` | 13.0.0 | 2048 MB / 1 CPU | **3** | **34,0 sn** (36,3 / 26,5 / 39,3) |

## Gerçek donanım doğrulaması (13.12.2026)

İlk gerçek doğrulama, yukarıdaki tablodaki ev bilgisayarında yapıldı. Simülasyon modu **kullanılmadı** (`/api/system/health` → `"simulated": false`).

**`check-host.sh`:** ✓ (binder için `!` uyarısı: binderfs var, `/dev/binder` yok, bu düzende Redroid çalıştı)

**`verify-real-device.sh`:**
| Adım | Sonuç |
|---|---|
| Uyumluluk (API) | ✓ Linux, x86_64, cgroup v2, ADB 1.0.41, Docker 29.10.2 · binderfs `!` |
| Android 13 cihazı oluştur + başlat | ✓ **76 sn**'de önyüklendi (imaj indirme dahil) |
| Ekran görüntüsü | ✓ 720×1280 PNG; durum çubuğu ve gezinme tuşları görünür (gözle kontrol edildi) |
| ADB: tuş gönderme, paket listesi | ✓ |
| Sonuç | **"SONUÇ: GERÇEK Android cihazı başlatıldı, kontrol edildi ve kapatılıyor. ✓"** |

**Gerçek kapasite testi** (panel API'si `POST /api/system/capacity-tests`, en fazla 6 cihaz, 2048 MB / 1 CPU):
| Cihaz | Önyükleme | Boş RAM | CPU | Yük (1 dk) |
|---|---|---|---|---|
| 1 | 36,3 sn | 8453 MB | %30,6 | 2,91 |
| 2 | 26,5 sn | 7638 MB | %38,9 | 4,13 |
| 3 | 39,3 sn | 6948 MB | %32,8 | 5,74 |
| 4 | — | — | — | — |

4. cihaz **güvenlik nedeniyle başlatılmadı**: "Yetersiz RAM: bu cihaz için 2398 MB gerekli, güvenle kullanılabilir 707 MB var (ana sisteme 2048 MB ayrıldı)". Bu, çalışan cihazlara ayrılan RAM'e göre yapılan bir hesaptır, ölçülen boş RAM'e göre değil. Tahmin (3) ile ölçüm (3) aynı çıktı.

### Bu kurulumda bulunan ve düzeltilen hatalar
1. **Ubuntu penceresi kapanınca panel kapanıyordu.** WSL boşta kalan dağıtımı kapatıyor, tarayıcıda `502` görünüyordu. `.wslconfig` içine `vmIdleTimeout=-1` ve `[general] instanceIdleTimeout=-1` eklendi; hiçbir pencere açık değilken 90 sn çalışmaya devam ettiği doğrulandı. Belgeler güncellendi.
2. **Özel çekirdekte Docker açılmıyordu** (`Extension addrtype ... missing kernel module`). `make modules_install` + açılışta yüklenen modül listesi eklendi (docs/WSL2.md adım 5).
3. **`data/initial-admin-password.txt` ana makine kullanıcısı tarafından okunamıyordu.** Konteyner root olarak `0600` izniyle yazıyordu; artık dosya `data/` klasörünün sahibine devrediliyor (izin `0600` kalıyor). Birim testi eklendi.
4. **`verify-real-device.sh` geride cihaz kaydı bırakıyordu.** Silme işlemi sabit 15 sn bekledikten sonra yapılıyordu; cihaz hâlâ "stopping" durumundaysa `409` dönüyordu. Artık cihaz durana kadar yeniden deneniyor.
