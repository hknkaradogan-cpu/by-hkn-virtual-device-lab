# BY-HKN — Güvenlik

## Uygulananlar
| Konu | Nasıl |
|---|---|
| Yönetici girişi | İlk açılışta rastgele parola üretilir (`data/initial-admin-password.txt`, izin 600). Varsayılan/zayıf parola yoktur |
| Parola saklama | bcrypt (12 tur). Düz metin saklanmaz |
| Oturum yönetimi | JWT (HS256) + veritabanında oturum kaydı (jti). Çıkış, parola değişimi ve "tüm oturumları kapat" belirteçleri anında geçersiz kılar. Varsayılan süre 8 saat |
| Kaba kuvvet koruması | Aynı kullanıcı+IP için 15 dk içinde 5 hatalı deneme → 15 dk kilit |
| API yetkilendirmesi | `/api/system/health` dışındaki tüm uç noktalar giriş ister; işlem kayıtları ve kapasite testi yönetici ister |
| WebSocket | Belirteç URL'de değil, bağlantıdan sonraki ilk mesajda gönderilir (sunucu/Nginx kayıtlarına düşmez) |
| Dosya yükleme | Uzantı, boyut sınırı (akış sırasında), ZIP imzası, manifest ve `classes.dex` varlığı, güvensiz yol (`../`) ve zip-bombası kontrolü; SHA-256; müşteri başına klasör |
| APK izolasyonu | APK'lar yalnızca Redroid konteynerlerinde çalışır; her cihazın ayrı `/data` birimi, RAM/CPU sınırı vardır. Riskli izinler (SMS, erişilebilirlik, cihaz yöneticisi…) işaretlenir |
| ADB portu | Cihaz konteynerlerinde **port yayınlanmaz**. ADB yalnızca `byhkn-devices` iç Docker ağından erişilebilir (birim testiyle doğrulanır) |
| Panel erişimi | Varsayılan olarak yalnızca `127.0.0.1` üzerinde dinler |
| Komut enjeksiyonu | ADB komutları argüman listesiyle çalışır; paket/aktivite adları ve tuş kodları regex ile doğrulanır |
| Müşteri ayrımı | APK/proje/test/hata kayıtları müşteriye bağlı ve taşınamaz; müşteriye ayrılmış cihaz başka müşterinin APK'sını kabul etmez; atama değişince cihaz verisi silinir |
| İşlem kayıtları | Giriş/başarısız giriş, cihaz işlemleri, APK yükleme/kurma, test, rapor, müşteri işlemleri, IP ile birlikte |
| HTTP başlıkları | `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy` |

## Bilmeniz gereken riskler
1. **Docker soketi:** API konteyneri cihaz oluşturmak için `/var/run/docker.sock`'a erişir. Bu, ana makinede root yetkisine eşdeğerdir. Panel hesabını ele geçiren biri teorik olarak sunucuyu ele geçirebilir. → Güçlü parola kullanın, paneli internete açmayın.
2. **Redroid `--privileged` çalışır.** Bu Redroid'in gereksinimidir. Kötü amaçlı bir APK konteynerden kaçış açığı ararsa yalıtım tam değildir. → Güvenilmeyen APK'ları ayrı, hassas veri içermeyen bir sunucuda test edin.
3. **Cihazlar internete çıkabilir** (uygulamalar için gerekli). Kötü amaçlı APK ağ trafiği üretebilir.
4. **HTTPS yerleşik değildir.** Yerel ağ dışında kullanacaksanız ters vekil + TLS veya VPN kullanın.
5. Bu bir antivirüs değildir; APK analizi yalnızca yapısal doğrulama ve izin işaretlemesidir.

## Öneriler
- İlk girişten sonra parolayı değiştirin ve `data/initial-admin-password.txt` dosyasını silin.
- `.env` dosyasını paylaşmayın (`BYHKN_SECRET_KEY` içerir).
- Uzak erişim için SSH tüneli veya VPN.
