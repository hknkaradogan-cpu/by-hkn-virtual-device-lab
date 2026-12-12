# BY-HKN — Bilinen Eksikler ve Sınırlar

Bu liste dürüstçe tutulur. "Çalışıyor" denmeyen hiçbir şey çalışıyor varsayılmamalıdır.

## Doğrulama ile ilgili (en önemli)
1. **Gerçek Redroid önyüklemesi bu sürümün geliştirme ortamında test EDİLEMEDİ.** Geliştirme ortamının çekirdeğinde binder yoktu (`CONFIG_ANDROID_BINDER_IPC` kapalı) ve Docker Hub erişimi kapalıydı. Redroid entegrasyon kodu (konteyner parametreleri, ADB bağlantısı, önyükleme bekleme) birim testleriyle ve Redroid belgeleriyle uyumlu yazıldı, ancak **gerçek cihaz kanıtı ilk kez sizin sunucunuzda** `scripts/verify-real-device.sh` ile alınacaktır.
2. **Docker imajları bu ortamda derlenemedi** (Docker Hub engelli). `docker compose config` doğrulandı; Dockerfile'lar standarttır. İlk `./scripts/start.sh` çalıştırmasında bir derleme hatası olursa lütfen bildirin.
3. **Gerçek kapasite testi henüz hiçbir donanımda çalıştırılmadı.** DONANIM.md'deki tablo formüle dayalı tahmindir.

## Özellik sınırları
4. **ARM oyunları x86 sunucuda:** Yalnızca `arm64-v8a`/`armeabi-v7a` kodu içeren APK'lar x86_64 Redroid'e `INSTALL_FAILED_NO_MATCHING_ABIS` ile kurulamaz. Çözüm: ARM64 sunucu kullanmak veya Redroid'e native bridge (libndk) eklenmiş özel imaj (`BYHKN_REDROID_IMAGE_TEMPLATE` ile ayarlanabilir). Yükleme ekranı bu durumu uyarı olarak gösterir.
5. **Ekran akışı düşük FPS'lidir** (ızgara ~1, odak ~4 kare/sn, `screencap` tabanlı). Akıcı oyun izleme için scrcpy/H.264 entegrasyonu yapılmadı. Ses aktarımı yok.
6. **Ekran kaydı** Android `screenrecord` ile en fazla 180 sn'dir ve kayıt bitene kadar istek bekler.
7. **Appium:** Compose'da isteğe bağlı Appium servisi (`--profile appium`) vardır ve cihazlara iç ağdan bağlanabilir; ancak panelden Appium betiği yükleme/çalıştırma **yoktur**. Panel testleri ADB + UI Automator (metne dokun, metin var mı, monkey vb.) ile yerleşik olarak çalışır.
8. **GPU hızlandırma yok** (yazılım grafik). 3D oyunlar CPU'yu yoğun kullanır.
9. **Tek yönetici rolü:** Çoklu kullanıcı/rol yönetimi arayüzü yok (veri modeli `role` alanını destekler).
10. **Tek sunucu:** Cihazları birden fazla sunucuya dağıtma (küme) yok. 100+ eşzamanlı cihaz için güçlü tek sunucu gerekir.
11. **Veritabanı göçleri (Alembic) yok:** Şema `create_all` ile oluşturulur. Sürüm yükseltmelerinde şema değişirse elle göç gerekebilir. PostgreSQL bağlantısı desteklenir ama otomatik testleri SQLite ile yapılmıştır.
12. **Google Play Hizmetleri yok:** Standart Redroid imajları GMS içermez; Play Store gerektiren uygulamalar düzgün çalışmayabilir.
13. **HTTPS yerleşik değil:** Ters vekil ile eklenmelidir.
14. **E-posta ile rapor gönderimi yok:** PDF indirilip elle gönderilir.
15. **API hız sınırı** yalnızca girişte vardır.

## Yol haritası önerisi
1. Kullanıcı sunucusunda `verify-real-device.sh` + kapasite testi → sonuçları TEST-RAPORU.md'ye ekleme
2. scrcpy tabanlı yüksek FPS odak akışı
3. Native bridge'li imaj seçeneği ve ABI'ye göre otomatik cihaz seçimi
4. Appium betiği yükleme ve çalıştırma
5. Alembic göçleri, çoklu kullanıcı/rol
6. Çoklu sunucu (düğüm) desteği
