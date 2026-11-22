# The Impact of Football Matches on Local Traffic Patterns in Istanbul

Ders projesi (Merve + Emre). Soru: Süper Lig maçlarında stadyum çevresindeki geohash hücrelerinde ortalama trafik hızı,
maç öncesi, sırası ve sonrasında benzer maçsız günlere göre düşüyor mu? Kapsam: 5 stadyum (Fenerbahçe, Beşiktaş,
Galatasaray, Başakşehir, Kasımpaşa), Ağustos 2020 – Ocak 2025, 425 iç saha maçı.

- Ortak kurallar, şemalar, hipotezler: [PROJE_REHBERI.md](PROJE_REHBERI.md)
- Kararların gerekçeleri: [KARARLAR.md](KARARLAR.md)
- Sütun sütun veri sözlüğü: [docs/data_dictionary.md](docs/data_dictionary.md)
- İBB verisinin kapsamı ve kalitesi: [docs/IBB_KAPSAM_OZETI.md](docs/IBB_KAPSAM_OZETI.md)
- H1 ve placebo sonuçları: [reports/H1_ANALIZ_RAPORU.md](reports/H1_ANALIZ_RAPORU.md)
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
| 10 | `python -m unittest discover -s tests -v` | ikisi | otomatik kontroller |

Beklenen kontrol çıktıları: 6. adımın sonunda **"295 maç, H1 ana örneklem (overlap=0): 283 maç"**, 8. adımın sonunda
**"q < 0.05 olan keşifsel test: 15 / 24"**.

## Hangi tabloyu ne için kullanırım?
| Dosya | Bir satır | Ne için |
|---|---|---|
| `data/processed/analysis_dataset.parquet` | hücre × saat (3,78 milyon satır, 95 hücre) | Faz 2 modelleme, betimsel analiz |
| `data/processed/match_effects.csv` | maç × pencere × halka grubu | H1 ve keşifsel testler (birim = maç) |
| `data/processed/match_effects_hourly.csv` | maç × göreli saat × halka grubu | Saatlik eğriler |
| `data/interim/control_days_audit.csv` | maç | Hangi maç neden analize girmedi |

Ayrıntılı sütun açıklamaları: [docs/data_dictionary.md](docs/data_dictionary.md).

## Veri kaynakları
- İBB Saatlik Trafik Yoğunluk Veri Seti (data.ibb.gov.tr, CKAN API)
- Maç fikstürleri: Türkiye Futbol Federasyonu (tff.org)
- Hava durumu: Open-Meteo Historical Weather API
- Resmi tatiller: `holidays` paketi; COVID kısıtlamaları: İçişleri Bakanlığı genelgeleri (kaynak listesi [docs/CALENDAR_SOURCES.md](docs/CALENDAR_SOURCES.md))

## AI kullanımı
Bu projede Claude (Merve) ve ChatGPT/Codex (Emre) kullanıldı. Hangi dosyada ne için kullanıldığı ve nasıl
doğrulandığı: [docs/AI_USAGE.md](docs/AI_USAGE.md).
