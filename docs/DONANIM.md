# BY-HKN — Donanım Gereksinimleri ve Kapasite

## Temel kural
**Profil sayısı sınırsızdır, çalışan cihaz sayısı donanıma bağlıdır.** 500 profil oluşturmak birkaç kilobayt veritabanı kaydıdır; 500 cihazı aynı anda çalıştırmak bir veri merkezi gerektirir.

## Cihaz başına yaklaşık tüketim (Redroid, yazılım grafik)

| Kaynak | Boşta | Uygulama/oyun açıkken | Önyükleme anı |
|---|---|---|---|
| RAM | ~1,0–1,5 GB | 1,5–3 GB | — |
| CPU | ~0,1–0,3 çekirdek | 0,5–2+ çekirdek (3D oyunlarda daha fazla) | 1–2 çekirdek, 20–90 sn |
| Disk | İmaj ~1–2 GB (sürüm başına bir kez) + cihaz verisi 0,5–3 GB | | |

> Bu değerler genel deneyime dayalı **tahminlerdir**. Sizin sunucunuzdaki gerçek değer için panelde **Gerçek kapasite testi** çalıştırın.

## Tahmini eşzamanlı cihaz sayısı (2 GB RAM / 1 CPU profilleri)

BY-HKN formülü: `(Toplam RAM − 2 GB ayrılan) ÷ (cihaz RAM + 350 MB ek yük)`, CPU ve disk ile sınırlandırılır.

| Sunucu | Tahmini eşzamanlı cihaz | Uygun kullanım |
|---|---|---|
| 8 GB RAM, 4 çekirdek | **2** | Deneme, tek uygulama testi |
| 16 GB RAM, 8 çekirdek | **5–6** | Küçük ekip, uyumluluk testi (Android 11–15) |
| 32 GB RAM, 16 çekirdek | **12** | Orta ölçekli test |
| 64 GB RAM, 32 çekirdek | **25–26** | Yoğun otomasyon |
| 128 GB RAM, 64 çekirdek | **~53** | Büyük laboratuvar |
| 256 GB RAM, 96–128 çekirdek | **~100** | 100 eşzamanlı cihaz hedefi |

**100 cihazı aynı anda çalıştırmak için** gerçekçi olarak ~256 GB RAM, 96+ çekirdek ve hızlı NVMe disk gerekir — veya bu yük birden çok sunucuya bölünmelidir (çoklu sunucu desteği henüz yok; bkz. bilinen eksikler).

## Grafik yoğun oyunlar
Redroid varsayılan olarak **yazılım grafik** (`gpu_mode=guest`) kullanır; 3D oyunlarda her cihaz CPU'yu çok daha fazla kullanır. Oyun testi için cihaz başına 2–4 çekirdek planlayın. GPU hızlandırma (`gpu_mode=host`, Mesa/virgl) mümkündür ancak sürücüye bağlıdır ve bu sürümde hazır gelmez.

## Disk
- NVMe SSD şiddetle önerilir; HDD'de önyükleme dakikalar sürebilir.
- Her Android sürümü için ayrı imaj indirilir (~1 GB sıkıştırılmış).

## Mimari
- **x86_64:** En yaygın. Yalnızca ARM kodu içeren oyunlar için native bridge gerekir (henüz dahil değil).
- **ARM64 (ör. Ampere sunucular):** ARM oyunları doğrudan çalışır; x86 sunuculara göre oyun uyumluluğu daha iyidir.

## Kapasite testi nasıl çalışır?
1. Seçtiğiniz ayarlarla geçici cihazları **teker teker** başlatır.
2. Her cihaz için: önyükleme süresi, boş RAM, CPU kaydedilir.
3. Şunlardan biri olunca durur: kapasite koruması reddeder, cihaz açılamaz veya açılış süresi sınırı aşılır.
4. Tüm geçici cihazları durdurur ve siler.
5. Sonuç: **"N cihaz kararlı çalıştı"** + ölçüm tablosu. Simülasyon modunda sonuç gerçek ölçüm değildir ve öyle işaretlenir.
