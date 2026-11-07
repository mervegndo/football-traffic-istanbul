# COM0411 Proje 3: veri toplama hattı

Futbol maçları ve İstanbul trafiği için üç kaynağı toplayıp tek bir stadyum-saat tablosunda birleştirir.

## Kurulum ve çalıştırma
```
pip install -r requirements.txt
python data_pipeline.py ibb        # İBB aylık CSV'ler (2023-08 → 2025-01); her dosyayı indirir, stadyum hücrelerini süzer, ham dosyayı siler
python data_pipeline.py weather    # Open-Meteo saatlik hava (her stadyum için)
python data_pipeline.py tff        # TFF 2023-24 ve 2024-25 fikstürü
python data_pipeline.py merge      # data/processed/panel.csv.gz ve match_coverage.csv
python data_pipeline.py report     # aylık eksik gün/saat raporu
```
Çıktılar `data/processed/` altına yazılır. Komutlar yeniden çalıştırılabilir (işlenmiş ay atlanır, `--force` ile zorlanır).
Ham aylık dosyalar ~100–140 MB, toplam yaklaşık 2,5 GB indirilir ama hiçbiri saklanmaz (`--keep-raw` ile saklanır).

## Ne test edildi, ne edilmedi
**Test edildi** (gerçek Ekim 2023 ve Ocak 2025 dosyalarıyla): İBB dosyası işleme, kapsama raporu, stadyum hücresi süzme.
**Sahte verilerle test edildi:** TFF satır ayrıştırıcı, hava JSON ayrıştırıcı, birleştirme ve maç kapsama hesabı.
**Hiç test edilmedi (ağ erişimi yoktu):** İBB indirme adresleri, TFF sayfalarının gerçek HTML'i, Open-Meteo çağrısı.
İlk çalıştırmada şunlara bakın:
- `tff` her hafta için "N maç" yazdırır. 20 takımlı sezonda haftada 10 maç beklenir; 0 ya da tuhaf sayı çıkarsa
  `data/raw/tff/*.html` dosyasını açıp `parse_week_html` fonksiyonunu o HTML'e göre uyarlayın.
- 2024-25 sezonunda takım sayısını ve hafta sayısını TFF sayfasında doğrulayın (`--max-week`).

## Dikkat
- **Stadyum koordinatları yaklaşık** (hafızadan). `STADIUMS` sözlüğünü harita üzerinden doğrulayın.
  İstanbul'daki diğer kulüpler (Karagümrük, Eyüpspor, İstanbulspor, Pendikspor) tanımlı değil; eklemek için koordinat gerekir.
- **TFF sezon sayfa numaraları** (`TFF_SEASONS`) TFF'nin arşiv bağlantılarından alındı; tarayıcıda açıp doğrulayın.
  Betik robots.txt'e uyar ve sayfalar arasında 2 sn bekler, ama **TFF kullanım koşullarını siz okuyun**.
- **Saat dilimi belirsiz:** Ekim 2023 ile Ocak 2025 akşam trafik zirveleri arasında ~2 saat fark var. Bunun mevsimsel mi
  zaman damgası kaynaklı mı olduğu bilinmiyor. `merge --tz-shift` ile kaydırıp maç saatine göre hız düşüşünün hangi
  saatte olduğuna bakarak test edin.
- **Eksik veri:** Ekim 2023'te 2, 5 ve 14 Ekim günleri tamamen yok. `match_coverage.csv`, her maç penceresinde kaç saat
  trafik verisi olduğunu gösterir; düşük kapsamlı maçları analizden çıkarın ya da duyarlılık analizi yapın.
- Beşiktaş'ın kendi geohash hücresi (`sxk9kn`) İBB verisinde yok; panelde komşu hücreler kullanılır.
- İBB `NUMBER_OF_VEHICLES` göreli yoğunluk göstergesidir, toplam trafik hacmi değil (PDF de böyle söylüyor).

## Atıf
Hava verisi: Open-Meteo.com (Zippenfenig, 2023); Copernicus Climate Change Service / ERA5.
Trafik: İBB Açık Veri Portalı, Saatlik Trafik Yoğunluk Veri Seti (İBB Açık Veri Lisansı).
