# By-Hkn — Android Virtual Device Lab

Android uygulama ve oyunlarını kontrollü sanal cihazlarda test etmek için laboratuvar yönetim sistemi.

## Durum

Bu depo ilk geliştirme iskeletidir. Panel ve API başlangıç altyapısı hazırlanmıştır. Henüz gerçek Android sanal cihazlarını başlatan, ekranlarını yayınlayan veya 100 cihazı çalıştırdığı doğrulanmış bir sistem değildir. Bunlar uyumlu Linux sunucu, Android container imajı ve kernel desteği üzerinde entegrasyon ve yük testi gerektirir.

## Mimari
- Frontend: React + TypeScript + Vite
- Backend: Python + FastAPI
- Çalıştırma: Docker Compose
- Android katmanı: Uyumlu Linux host üzerinde Redroid/ADB entegrasyonu (henüz etkinleştirilmedi)

## Başlatma
Docker Desktop (WSL2 backend) veya Linux Docker Engine ve Docker Compose gerekir.

    docker compose up --build

Panel: http://localhost:5173
API: http://localhost:8000
API belgeleri: http://localhost:8000/docs
Sağlık kontrolü: http://localhost:8000/health

WSL2 üzerinde gerçek Android container çalıştırma desteği host kernel ve imaj gereksinimlerine bağlıdır. Önce Linux host uyumluluğu doğrulanmalıdır.

## Güvenlik
Bu başlangıç sürümünde kimlik doğrulama ve müşteri izolasyonu henüz uygulanmamıştır. Paneli internete açık yayınlamayın. ADB portlarını internete açmayın. APK çalıştırma eklenmeden önce dosya doğrulama, izolasyon, kota ve denetim kayıtları uygulanmalıdır.

## Yol haritası
1. [x] Panel ve API iskeleti
2. [ ] Kalıcı veritabanı ve kimlik doğrulama
3. [ ] Android host ön kontrolü ve Redroid entegrasyonu
4. [ ] Cihaz başlat/durdur ve ADB yaşam döngüsü
5. [ ] Ekran görüntüsü ve canlı yayın
6. [ ] APK yükleme, kurma ve test senaryoları
7. [ ] Logcat, hata sınıflandırma ve raporlama
8. [ ] Kaynak izleme, eşzamanlılık sınırları ve yük testleri
