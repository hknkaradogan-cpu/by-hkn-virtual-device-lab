# BY-HKN — Test Raporu

**Tarih:** 12.12.2026 · **Sürüm:** 1.0.0
**Test ortamı:** Linux 6.18 (bulut geliştirme sanal makinesi), 2 CPU çekirdeği, 8 GB RAM, Python 3.13, Node 22

## Özet

| Kontrol | Sonuç | Açıklama |
|---|---|---|
| Backend birim + API testleri | ✅ **37/37 geçti** | `cd backend && pytest -q` |
| Kod kalite kontrolü (ruff E/F/W) | ✅ Temiz | |
| Panel TypeScript + üretim derlemesi | ✅ Hatasız | `npm run build` |
| Panel uçtan uca tarayıcı testi | ✅ Geçti (simülasyon modunda) | Ayrıntı aşağıda |
| `docker compose config` | ✅ Geçerli | |
| Kabuk betikleri sözdizimi | ✅ Geçerli | `bash -n scripts/*.sh` |
| Uyumluluk kontrolü (`check-host.sh`) | ✅ Doğru çalıştı | Ortamda binder olmadığını **doğru tespit etti** ve başarısız döndü |
| Docker imajı derleme | ⛔ **Yapılamadı** | Geliştirme ortamından Docker Hub erişimi engelli |
| **Gerçek Android (Redroid) önyüklemesi** | ⛔ **Yapılamadı** | Ortam çekirdeğinde `CONFIG_ANDROID_BINDER_IPC` kapalı; Redroid çalışamaz |
| **Gerçek kapasite testi** | ⛔ **Yapılamadı** | Aynı neden |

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
| _(doldurulacak)_ | | | | |
