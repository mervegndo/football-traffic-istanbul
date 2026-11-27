# The Impact of Football Matches on Local Traffic Patterns in Istanbul

Ders projesi (Merve + Emre). Soru: Süper Lig maçlarında stadyum çevresindeki geohash hücrelerinde ortalama trafik hızı,
maç öncesi, sırası ve sonrasında benzer maçsız günlere göre düşüyor mu? Kapsam: 5 stadyum (Fenerbahçe, Beşiktaş,
Galatasaray, Başakşehir, Kasımpaşa), Ağustos 2020 – Ocak 2025, 425 iç saha maçı.

- Ortak kurallar, şemalar, hipotezler: [PROJE_REHBERI.md](PROJE_REHBERI.md)
- Kararların gerekçeleri: [KARARLAR.md](KARARLAR.md)
- Sütun sütun veri sözlüğü: [docs/data_dictionary.md](docs/data_dictionary.md)
- İBB verisinin kapsamı ve kalitesi: [docs/IBB_KAPSAM_OZETI.md](docs/IBB_KAPSAM_OZETI.md)
- H1 ve placebo sonuçları (Faz 1): [reports/H1_ANALIZ_RAPORU.md](reports/H1_ANALIZ_RAPORU.md)
- H1 regresyon modeli (final): [reports/MODEL_H1_RAPORU.md](reports/MODEL_H1_RAPORU.md), sade anlatım [docs/KOD_ACIKLAMA_model_h1.md](docs/KOD_ACIKLAMA_model_h1.md)
- Ek analizler: [reports/EXTENSIONS_RAPORU.md](reports/EXTENSIONS_RAPORU.md), araç sayısı [reports/ARAC_SAYISI_RAPORU.md](reports/ARAC_SAYISI_RAPORU.md)
- Makine öğrenmesi: [ML_RAPORU.md](reports/ML_RAPORU.md) (LightGBM + SHAP), [ML_KARSILASTIRMA.md](reports/ML_KARSILASTIRMA.md) (Ridge / Random Forest / LightGBM), [ML_SINIFLANDIRMA.md](reports/ML_SINIFLANDIRMA.md) (anormal yavaşlama, hata analizi), [ML_AYAR_ARAMASI.md](reports/ML_AYAR_ARAMASI.md) (ayar araması)
- Konser ve yol kapama ekleri: [KONSER_RAPORU.md](reports/KONSER_RAPORU.md) (stadyum çevresindeki konserler), [KAPAMA_RAPORU.md](reports/KAPAMA_RAPORU.md) (İBB UYM yol kapama duyuruları)
- Raylı sistem eki: [RAYLI_RAPORU.md](reports/RAYLI_RAPORU.md) (maç günü stadyuma yakın metro, Marmaray, tramvay istasyonlarında yolcu artışı)
- Veri bilimi ekleri: [YONTEM_KARSILASTIRMA.md](reports/YONTEM_KARSILASTIRMA.md) (aynı etki üç yöntemle), [ML_KUMELEME.md](reports/ML_KUMELEME.md) (maç tipleri, k-ortalamalar), [CONFORMAL_ARALIKLAR.md](reports/CONFORMAL_ARALIKLAR.md) (tahmin aralıkları), [GUC_ANALIZI.md](reports/GUC_ANALIZI.md) (KAS ve IBFK için güç analizi)
- Literatür (APA): [docs/LITERATUR.md](docs/LITERATUR.md)

⚠️ Repo'yu OneDrive/Google Drive ile senkronize olan bir klasöre koymayın.

## Kurulum
```powershell
git clone <repo-url>
cd football-traffic-istanbul
python -m venv .venv                 # Python 3.13
.\.venv\Scripts\Activate.ps1         # macOS/Linux: source .venv/bin/activate
pip install -r requirements-lock.txt # aynı paket sürümleri (yoksa requirements.txt)
```
PowerShell "running scripts is disabled" derse önce: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`

## Veri nerede?
Veri dosyaları GitHub'da değil (çok büyük, `.gitignore`). Ortak Google Drive klasörü **FoDS Project**:

| Drive klasörü | Repo'da koyulacağı yer | İçerik |
|---|---|---|
| `ham_veri_yedek/ibb_backup/` | `data/raw/ibb_backup/` | 61 aylık İBB CSV'sinin doğrulanmış `.gz` yedeği + `manifest.jsonl` (SHA-256) |
| `interim/` | `data/interim/` | Süzülmüş ve birleştirilmeye hazır ara tablolar |
| `processed/` | `data/processed/` | Analiz veri seti ve maç etkileri |

Sadece analizi tekrar etmek isteyen `interim/` ve `processed/` klasörlerini indirip aşağıdaki 7–10. adımları çalıştırabilir.
Her şeyi sıfırdan üretmek isteyen 1. adımdan başlar.

## Çalıştırma sırası
Proje kökünde, `.venv` açıkken:

| # | Komut | Sorumlu | Çıktı |
|---|---|---|---|
| 1 | `python src/collect_ibb.py run --start 2020-01 --end 2025-01 --backup` sonra `python src/collect_ibb.py combine` | Merve | `data/interim/traffic_cells.parquet`, `citywide_hourly.parquet`, `ibb_coverage.csv` |
| 2 | `python src/build_dataset.py panel` | Merve | `cell_panel.csv` (sabit hücre paneli), `stadium_hourly.parquet` |
| 3 | `python src/collect_fixtures.py`, `python src/collect_weather.py`, `python src/collect_calendar.py` | Emre | `matches.csv`, `weather_hourly.csv`, `calendar.csv`, `curfews.csv` |
| 4 | `python src/control_days.py` (sağlamlık için ayrıca `--weeks 2`) | Emre | `control_days.csv`, `control_days_audit.csv` |
| 5 | `python src/build_dataset.py merge` | Merve | `data/processed/analysis_dataset.parquet` |
| 6 | `python src/build_dataset.py events` | Merve | `match_windows.parquet`, `match_windows_cells.parquet`, `match_effects.csv`, `match_effects_hourly.csv` |
| 7 | `python src/analyze_h1.py` | Emre | `h1_*.csv`, `placebo_*.csv`, `reports/H1_ANALIZ_RAPORU.md`, `reports/figures/h1_*.png` |
| 8 | `python src/analyze_exploratory.py` | Merve | `exploratory_tests.csv`, `exploratory_groups.csv`, `exploratory_regression.csv`, `stadium_types.csv` |
| 9 | `python src/make_figures.py` | Merve | `reports/figures/fig1…fig6.png`, `descriptive_*.csv` |
| 10 | `python src/collect_calendar_faz2.py` | Merve | `calendar_faz2.csv` (okul tatili, Ramazan, iftar saati) |
| 11 | `python src/collect_events.py` (Wikipedia'yı yeniden okumak için `--refresh`) | Merve | `events.csv` (stadyumdaki diğer maçlar, İstanbul Maratonu) |
| 12 | `python src/model_h1.py` (hızlı deneme: `--skip-slow`) | Merve | `model_h1_*.csv`, `model_h1_manifest.json`, `reports/MODEL_H1_RAPORU.md`, `reports/figures/model_*.png` |
| 13 | `python src/collect_attendance.py` | Merve | `attendance.csv` (Wikipedia seyirci sayıları, `data/external/` anlık görüntüsünden) |
| 14 | `python src/model_extensions.py` (hızlı deneme: `--perms 200`) | Merve | `ext_*.csv`, `reports/EXTENSIONS_RAPORU.md` (mesafe, seyirci doz-etki, maç sonucu/derbi, permütasyon testi) |
| 15 | `python src/ml_predict.py` | Merve | `ml_*.csv`, `reports/ML_RAPORU.md` (LightGBM: maç bilgisiyle / maç bilgisi olmadan tahmin, SHAP) |
| 16 | `python src/ml_compare.py` (hızlı deneme: `--rf-trees 50`) | Merve | `ml_compare_*.csv`, `reports/ML_KARSILASTIRMA.md` (Ridge, Random Forest ve LightGBM karşılaştırması) |
| 17 | `python src/ml_classify.py` | Merve | `ml_class_*.csv`, `ml_error_*.csv`, `reports/ML_SINIFLANDIRMA.md` (anormal yavaşlama sınıflandırması, karmaşıklık matrisi, kalibrasyon, hata analizi) |
| 18 | `python src/ml_tune.py` (hızlı deneme: `--n-configs 4`) | Merve | `ml_tune_*.csv`, `reports/ML_AYAR_ARAMASI.md` (iç içe zaman sıralı ayar araması) |
| 19 | `python src/model_vehicles.py` | Merve | `model_vehicles_*.csv`, `reports/ARAC_SAYISI_RAPORU.md` (H1 modeli, sonuç: araç sayısı) |
| 20 | `python src/model_concerts.py` (hızlı deneme: `--skip-ml`) | Merve | `konser_*.csv`, `reports/KONSER_RAPORU.md` (stadyumların yakınındaki konserler: konserin kendi etkisi, H1 sonucunun konserlere karşı sağlamlığı, LightGBM + konser bilgisi, aynı akşam maç + konser vaka incelemesi; konser listesi `data/external/concerts_setlistfm_2021_2025.csv` anlık görüntüsünden) |
| 21 | `python src/model_closures.py` (duyuruları yeniden indirmek isterseniz önce `python src/collect_uym.py`) | Merve | `kapama_*.csv`, `reports/KAPAMA_RAPORU.md` (İBB UYM yol kapama duyuruları: maç günü kapamaları ve zamanlaması, events.csv'de olmayan futbol günleri, H1 sonucunun maç dışı kapamalara karşı sağlamlığı; duyurular `data/external/uym_duyurular_2020_2025.csv` anlık görüntüsünden) |
| 22 | `python src/model_rail.py` (istasyon verisini yeniden indirmek isterseniz önce `python src/collect_rail.py`) | Merve | `rail_*.csv`, `reports/RAYLI_RAPORU.md` (İBB istasyon bazlı günlük yolcu verisi: maç günü stadyuma yakın istasyonlara giren yolcu, maçtan önceki ve sonraki günlerle olay çalışması, seyircinin ne kadarının raylı sistemle döndüğü; veri `data/external/rail_istasyon_gunluk_2021_2025.csv` anlık görüntüsünden) |
| 23 | `python src/model_triangulation.py` | Merve | `triang_*.csv`, `reports/YONTEM_KARSILASTIRMA.md` (aynı maç etkisi üç yöntemle: kontrol günleri, panel model M1, maç bilgisi olmayan LightGBM'in "maç olmasaydı" tahmini; ortak maç örneklemi, maç başına uyum, ML plasebo kontrolü) |
| 24 | `python src/ml_cluster.py` | Merve | `kume_*.csv`, `reports/ML_KUMELEME.md` (maçların saatlik hız eğrisine göre k-ortalamalar kümelemesi, k seçimi, Ward ve bootstrap kararlılığı, kümenin maç öncesi bilgiyle tahmini) |
| 25 | `python src/ml_conformal.py` | Merve | `conformal_*.csv`, `reports/CONFORMAL_ARALIKLAR.md` (LightGBM tahminlerine bölünmüş ve Mondrian conformal aralıklar; test yılında kapsama ve genişlik) |
| 26 | `python src/model_power.py` | Merve | `guc_*.csv`, `reports/GUC_ANALIZI.md` (minimum saptanabilir etki: panel model SE'si ve Wilcoxon simülasyonu; seyirci sayısından beklenen etki) |
| 27 | `python src/make_dashboard.py` | Merve | `reports/dashboard/index.html` (etkileşimli sonuç gezgini; tarayıcıda açılır) |
| 28 | `python -m unittest discover -s tests -v` | ikisi | otomatik kontroller (84 test) |

**Hepsini tek komutla:** `python src/run_all.py` hücrelerden başlayarak (1, 2 ve 4-9 ile 12 ve 14-28. adımlar) zinciri sırayla çalıştırır; bir adım hata verirse durur ve `--from N` ile kaldığı yerden devam eder (`--list` adımları gösterir). Maç listesi, takvim, etkinlik ve seyirci verisi hücrelere bağlı olmadığı için bu komut onları yeniden toplamaz.

> **Düzeltme (27.11.2026):** Beşiktaş stadyumunun boylamı yanlış girilmişti (29,0073 yerine 28,99417; nokta ~1,1 km doğuda, verisi olmayan `sxk9kn` hücresine düşüyordu). Koordinat 5 dosyada düzeltildi, `tests/test_stadiums.py` bunu kontrol ediyor ve bütün zincir yeniden çalıştırıldı. Önce/sonra karşılaştırması: `python src/compare_runs.py --old <eski data/processed yedeği>` → [reports/DUZELTME_KARSILASTIRMA.md](reports/DUZELTME_KARSILASTIRMA.md).

Beklenen kontrol çıktıları (düzeltmeden sonra): 6. adımın sonunda **"295 maç, H1 ana örneklem (overlap=0): 283 maç"**, 8. adımın sonunda
**"q < 0.05 olan keşifsel test: 15 / 24"**, 12. adımın sonunda **"Model tablosu: 82,389 satır, 276 maç, 14,543 FE grubu"** ve maç sonrası etkisi **-10.5203** (düzeltmeden önce 80,286 satır, 14,161 grup, -9.2455); 13. adımın sonunda **"214 seyircili maçta sayı var, ... 0 skor uyuşmazlığı"**, 14. adımda permütasyon p değerleri **0.0005**; 20. ve 21. adımlarda **"M1_main, model_h1_results.csv ile en büyük fark: ... (AYNI)"**; 22. adımda **"seyircili maç: 195"** ve GS Seyrantepe için **16554.5543** fazladan giriş (KAS satırında `adj_p_holm` **0.1475**); 23. adımda **"ortak örneklem: 130 maç"** ve maç sonrası satırında **-14.4239 -14.7430 -14.9009**; 24. adımda **"251 maç"** ve lojistik regresyon doğruluğu **0.7956**; 25. adımda "Mondrian, maç bilgisi var" satırında maç sonrası kapsama **0.9135**; 26. adımda KAS maç sonrası MDE **2.390**.

## Hangi tabloyu ne için kullanırım?
| Dosya | Bir satır | Ne için |
|---|---|---|
| `data/processed/analysis_dataset.parquet` | hücre × saat (3,78 milyon satır, 95 hücre) | Faz 2 modelleme, betimsel analiz |
| `data/processed/match_effects.csv` | maç × pencere × halka grubu | H1 ve keşifsel testler (birim = maç) |
| `data/processed/match_effects_hourly.csv` | maç × göreli saat × halka grubu | Saatlik eğriler |
| `data/interim/control_days_audit.csv` | maç | Hangi maç neden analize girmedi |
| `data/processed/model_h1_results.csv` | senaryo × pencere | H1 regresyonu, sağlamlık, placebo, deplasman testi |
| `data/processed/model_h1_event_study.csv` | stadyum × göreli saat | Saat saat regresyon etkisi |
| `data/processed/konser_h1_saglamlik.csv`, `kapama_h1_saglamlik.csv` | senaryo × pencere | H1'in konserlere ve yol kapamalarına karşı sağlamlığı |
| `data/processed/kapama_duyurular.csv` | UYM duyurusu | Kategori, yakın stadyumlar, bağlandığı maç ve maça göre zamanı |
| `data/processed/rail_mac_etkileri.csv` | maç × istasyon grubu × gün | Maç günü (ve ±3 gün) istasyona giriş, kontrol günü medyanı, fark |
| `data/processed/triang_mac.csv` | maç × pencere | Aynı maçın kontrol günü (A) ve ML (C) etkisi |
| `data/processed/kume_maclar.csv` | maç | Maç tipi (küme) ve maç bilgileri |
| `data/processed/conformal_kapsama.csv` | yöntem × güven düzeyi × grup | Tahmin aralığının kapsaması ve genişliği |
| `data/processed/guc_panel.csv`, `guc_tasarim.csv` | stadyum (grup) × pencere | Etki, güven aralığı, minimum saptanabilir etki |

Ayrıntılı sütun açıklamaları: [docs/data_dictionary.md](docs/data_dictionary.md).

## Veri kaynakları
- İBB Saatlik Trafik Yoğunluk Veri Seti (data.ibb.gov.tr, CKAN API)
- Maç fikstürleri: Türkiye Futbol Federasyonu (tff.org)
- Hava durumu: Open-Meteo Historical Weather API
- Resmi tatiller: `holidays` paketi; COVID kısıtlamaları: İçişleri Bakanlığı genelgeleri (kaynak listesi [docs/CALENDAR_SOURCES.md](docs/CALENDAR_SOURCES.md))
- Okul tatilleri (MEB), Ramazan (Diyanet), stadyumdaki diğer etkinlikler (Wikipedia): [docs/CALENDAR_SOURCES_FAZ2.md](docs/CALENDAR_SOURCES_FAZ2.md)
- Seyirci sayıları: Wikipedia kulüp sezon sayfaları (`data/external/attendance_wikipedia_2021_2025.csv`)
- Konserler: setlist.fm (`data/external/concerts_setlistfm_2021_2025.csv`, 27.11.2026'da okundu)
- Yol kapama duyuruları: İBB Açık Veri Portalı, "Ulaşım Yönetim Merkezi Trafik Duyuruları Verisi" (`data/external/uym_duyurular_2020_2025.csv`, 27.11.2026'da okundu; yeniden indirmek: `python src/collect_uym.py`)
- Raylı sistem yolcu sayıları: İBB Açık Veri Portalı, "Raylı Sistemler İstasyon Bazlı Yolcu ve Yolculuk Sayıları" (günlük, 2021-2025; `data/external/rail_istasyon_gunluk_2021_2025.csv`, `python src/collect_rail.py` ile indirildi)

## AI kullanımı
Bu projede Claude (Merve) ve ChatGPT/Codex (Emre) kullanıldı. Hangi dosyada ne için kullanıldığı ve nasıl
doğrulandığı: [docs/AI_USAGE.md](docs/AI_USAGE.md).
