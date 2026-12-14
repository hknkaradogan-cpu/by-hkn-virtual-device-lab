# BY-HKN — Ana Uygulama Yol Haritası

Bu belge, kaynak kodu ve mevcut doğrulama raporlarına göre hazırlanmıştır. Bir özelliğin kodda bulunması, kullanıcının Windows bilgisayarında çalıştığının kanıtı değildir.

## Mevcut durum

| Alan | Kod durumu | Doğrulama / sınır |
|---|---|---|
| Yönetim paneli ve API | Var | Test raporunda panel E2E testi simülasyon modunda başarılı olarak kaydedilmiş. |
| Android profil ekleme, toplu profil, gruplar | Var | Profil oluşturmak gerçek Android başlatmaz; kaynak tüketimi cihaz başlatılırken oluşur. |
| Donanım ve kapasite görünümü | Var | Kapasite tahmini gerçek ölçüm değildir; başlatma koruması kaynak yetersizse işlemi reddeder. |
| Gerçek Android (Redroid) yaşam döngüsü | Kod var | TEST-RAPORU.md, 13.12.2026 tarihinde 3 eşzamanlı gerçek cihaz doğrulandığını bildiriyor. Bu sonuç özel Binder çekirdeği kullanılan kurulum içindir; mevcut Windows/Docker ayarlarının aynen bu durumda olduğu varsayılamaz. |
| APK yükleme, doğrulama, kurma/kaldırma/başlatma | API var | Gerçek cihazda uçtan uca APK testi mevcut PC'de yeniden doğrulanmadı. |
| Test senaryoları ve hata/ANR analizi | API ve servis kodu var | Simülasyon testleri gerçek cihaz uyumluluğunu kanıtlamaz. |
| Canlı ekran ve giriş kontrolü | WebSocket + ADB kodu var | Ekran görüntüsü tabanlı düşük FPS; akıcı oyun yayını değildir. |
| Ekran kaydı | ADB kodu var | En fazla 180 saniye; işlem kayıt bitene kadar bekler. |
| Müşteri, proje, görev, hata, PDF rapor | API kodu var | E-posta ile gönderim yok. |
| Telefonda PWA | PR #1'de var | HTTPS ve güvenli özel ağ erişimi kurulmadan uzaktan kullanım tamamlanmış sayılmaz. |
| Çoklu sunucu, Appium betiği, yüksek FPS H.264, ARM native bridge | Eksik | Bilinen eksikler belgesinde yol haritasında. |

## Kullanıcı bilgisayarına ilişkin değişmez kısıtlar

- WSL çekirdeği, .wslconfig ve Docker Desktop ayarları izinsiz değiştirilmez.
- Mevcut Docker/WSL kurulumu bozulma riski taşıyan bir deney için kullanılmaz.
- Gerçek Android başlatma, yalnızca Binder uyumluluğu ve ADB bağlantısı doğrulandıktan sonra başarılı sayılır.
- Profil adedi, eşzamanlı çalışan gerçek cihaz adedi olarak sunulmaz.
- Kullanıcının bilgisayarında çalıştırılmamış kod veya CI sonucu test edilmiş gibi gösterilmez.

## Sıradaki geliştirme ve doğrulama sırası

1. PR #1'in CI sonucunu kontrol et; başarısızsa hatayı düzelt, başarılıysa sonucu kayda geçir.
2. Windows başlat/durdur betiklerini mevcut kurulum ayarlarına dokunmadan statik olarak gözden geçir; Windows üzerinde çalıştırılmadan doğrulandı deme.
3. Gerçek cihaz için mevcut ortamın Binder/ADB/Docker uyumluluğunu salt-okunur kontrollerle doğrula. Uyumsuzsa WSL/Docker ayarlarını değiştirme; alternatif çalışma ortamını ayrıca planla.
4. Gerçek cihaz açıldıktan sonra panelden APK yükle → kur → başlat → ekranı görüntüle → logcat/ANR → PDF rapor akışını uçtan uca doğrula.
5. Telefon PWA'sı için HTTPS + VPN/özel erişim kurulumunu tamamla; portu doğrudan internete açma.
6. Sonraki faz: yüksek FPS ekran akışı, Appium betik çalıştırma, çoklu sunucu ve kullanıcı/rol yönetimi.

## Kaynak belgeler

- [README.md](../README.md)
- [docs/TEST-RAPORU.md](TEST-RAPORU.md)
- [docs/BILINEN-EKSIKLER.md](BILINEN-EKSIKLER.md)
- [docs/TELEFON-PWA.md](TELEFON-PWA.md)