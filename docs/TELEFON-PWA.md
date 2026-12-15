# BY-HKN telefonda uygulama gibi kullanma

Panel, PWA (Progressive Web App) olarak kurulabilecek şekilde hazırlanmıştır. Destekleyen Android tarayıcılarda panel açıldığında tarayıcı menüsünden **Uygulamayı yükle** veya **Ana ekrana ekle** seçilebilir.

## Önemli sınırlar

- Kurulum için HTTPS gerekir. İstisna olarak aynı bilgisayardaki `localhost` güvenli kabul edilir; telefonun bilgisayarın yerel IP adresiyle HTTP erişimi güvenli bağlam sayılmaz.
- PWA, PC'de çalışan BY-HKN sunucusuna bağlanan bir yönetim arayüzüdür. PC kapalıysa gerçek Android konteynerlerini başlatamaz.
- Çevrimdışı önbellek yalnızca uygulama kabuğunu tutar. Cihaz listesi, canlı ekran, ADB, APK yükleme ve yönetim API'leri için PC sunucusuna bağlantı gerekir.
- Paneli internete açık biçimde port yönlendirmeyle yayınlamayın. Telefon dış ağdan erişecekse önce HTTPS ve özel erişim (VPN/kimlik doğrulama) kurulmalıdır.

## Geliştirici notu

Service worker yalnızca üretim derlemesinde kaydedilir. `/api/` ve `/ws/` istekleri hiçbir zaman önbelleğe alınmaz.
