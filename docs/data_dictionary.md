# Data Dictionary

Her tablo için: kaynak, satır birimi (bir satır neyi temsil eder), satır sayısı, sütunlar (ad, tip, birim, açıklama, eksik değer oranı).
Kurallar ve tanımlar: `PROJE_REHBERI.md` bölüm 4. Tüm zamanlar **Europe/Istanbul yerel saati** (UTC+3).

> Bölüm sahipleri: **Merve** İBB tabloları ve birleşik tablolar (1–6), **Emre** maç, hava, takvim, kontrol günleri (7–11).
> Herkes sadece kendi bölümünü düzenler. Böylece Git'te çakışma olmaz.

---

## 1. `data/interim/traffic_cells.parquet` (Merve, `collect_ibb.py combine`)
- **Kaynak:** İBB Açık Veri Portalı, "Saatlik Trafik Yoğunluk Veri Seti", CKAN API ile 61 aylık CSV (01.2020–01.2025), 99,6 milyon ham satır.
- **Satır birimi:** bir stadyum halkasındaki bir geohash hücresi × bir saat. Ortak hücreler (BJK–KAS) her stadyum için ayrı satırdır.
- **Satır sayısı:** 4.335.900 · 113 farklı hücre · eksik değer yok (veri olmayan saatler satır olarak hiç yok).

| sütun | tip | birim | açıklama |
|---|---|---|---|
| `datetime_local` | datetime | saat | saatlik kutunun başlangıcı (İBB `DATE_TIME`) |
| `geohash` | str | – | 6 karakterlik geohash (~0,9 × 0,6 km) |
| `stadium_id` | str | – | FB, BJK, GS, IBFK, KAS |
| `ring` | int | – | 0 = stadyum hücresi, 1 = 8 komşu, 2 = sonraki 16 hücre |
| `min_speed` | int | km/s | o saatteki en düşük hız (medyan 6) |
| `max_speed` | int | km/s | o saatteki en yüksek hız (medyan 72; 250'ye kadar değerler var, sonuç değişkeni olarak kullanılmaz) |
| `avg_speed` | int | km/s | **ana sonuç değişkeni**, ortalama hız (medyan 32, aralık 1–171) |
| `n_vehicles` | int | araç | ölçülen araç sayısı. **Sadece göreli yoğunluk göstergesi**, gerçek trafik hacmi değil |

## 2. `data/interim/citywide_hourly.parquet` (Merve)
- **Satır birimi:** saat (tüm İstanbul) · 42.679 satır.
- `datetime_local`, `n_cells` (o saatte veri veren hücre sayısı, normalde ~2.450), `avg_speed_city` (hücrelerin ortalama hızı, km/s), `vehicles_city` (toplam araç).
- Kullanım: eksik saat tespiti, saat dilimi kontrolü, olası şehir geneli kontrol değişkeni. Haziran 2021'in son 10 gününde `n_cells` geçici olarak ~5.000.

## 3. `data/interim/ibb_coverage.csv` (Merve)
- **Satır birimi:** ay · 61 satır. Ayrıntı ve tablo: `docs/IBB_KAPSAM_OZETI.md`.
- Başlıca sütunlar: `ym`, `rows`, `cells_total`, `hours_expected`, `hours_present`, `hours_missing`, `missing_full_days`, `missing_partial_days`,
  `duplicate_rows_in_stadium_cells`, `speed_out_of_range_rows`, her stadyum için `<SID>__own_cell_present`, `<SID>__ring<k>_cells`, `<SID>__ring<k>_median_hours`.

## 4. `data/interim/cell_panel.csv` (Merve, `build_dataset.py panel`)
- **Satır birimi:** stadyum × hücre · 121 satır, 101'i panelde.

| sütun | açıklama |
|---|---|
| `stadium_id`, `geohash`, `ring` | hücre ve halkası |
| `hours_present` | tüm dönemde verisi olan saat sayısı |
| `share_hours` | `hours_present / 44.592` (01.01.2020–31.01.2025'teki tüm saatler) |
| `median_speed`, `median_vehicles` | hücrenin tipik hızı ve araç sayısı |
| `in_panel` | `share_hours ≥ 0,80` ise True (sabit hücre paneli) |
| `shared_with` | hücre başka bir stadyumun panelinde de varsa o stadyum (BJK↔KAS) |

## 5. `data/interim/stadium_hourly.parquet` (Merve, `build_dataset.py panel`)
- **Satır birimi:** stadyum × **her** saat (verisi olmayan saatler dahil) · 222.960 satır (5 × 44.592).

| sütun | açıklama | eksik |
|---|---|---|
| `n_panel_cells` | stadyumun panel hücre sayısı (FB 23, BJK 20, GS 22, IBFK 15, KAS 21) | – |
| `n_cells_present` | o saatte verisi olan panel hücresi sayısı (0 = veri yok) | – |
| `coverage` | `n_cells_present / n_panel_cells` | – |
| `speed_r0`, `speed_r1`, `speed_r2` | halka bazında hücrelerin basit ortalama hızı (km/s) | r0 %23,6 (BJK'nın halka 0'ı yok), diğerleri %4,4 |
| `speed_r01` | halka 0+1 ortalama hız, **H1'in ana ölçüsü** | %4,4 |
| `vehicles_r01` | halka 0+1 toplam araç (göreli) | %4,4 |

## 6. `data/processed/analysis_dataset.parquet` ve `match_windows.parquet` (Merve, `build_dataset.py merge` / `events`)
*Satır sayıları Emre'nin gerçek dosyalarıyla çalıştırınca doldurulacak.*

**`analysis_dataset.parquet`**: panel hücresi × saat. `traffic_cells` sütunlarına ek olarak:
`date`, `hour`, `dow` (0 = Pazartesi), `is_weekend`, `year_month`, `any_match_day` (o gün 5 stadyumdan birinde maç), `match_id`, `rel_hour` (−6…+6, sadece o stadyumun maçı etrafında),
`window` (pre/during/post/outside), `season`, `home_team`, `away_team`, `is_derby`, `fans_allowed`, `overlap_same_day`, hava sütunları (stadyum × saat), takvim sütunları (gün).

**`match_windows.parquet`**: (maç veya kontrol günü) × `rel_hour` −6…+6, stadyum düzeyinde.
`match_id`, `stadium_id`, `kickoff_local`, `date`, `kind` (match/control), `week_offset`, `rel_hour`, `datetime_local`, `window`, `stadium_hourly` sütunları, hava sütunları,
`window_coverage` (rel −3…+3 kapsamı), `valid` (kapsam ≥ %80), `any_match_day`, `is_public_holiday`, `is_arife`, `curfew_hours`.
Kontrol gününde maçın başlama **saati** kullanılır, yani aynı saatler karşılaştırılır.

---

## 7. `data/interim/matches.csv` (Emre)
*Emre dolduracak: kaynak sayfaları, 1.684 maç, sütunlar, `overlap_same_day`, `fans_allowed` geçiş tarihleri.*

## 8. `data/interim/weather_hourly.csv` (Emre)
*Emre dolduracak: Open-Meteo Historical Weather API, istek parametreleri (koordinatlar, değişkenler, `timezone=Europe/Istanbul`, model ayarı), 197.400 satır.*

## 9. `data/interim/calendar.csv` (Emre)
*Emre dolduracak.*

## 10. `data/interim/curfews.csv` (Emre)
*Emre dolduracak: her satırın resmî kaynağı.*

## 11. `data/interim/control_days.csv` (Emre)
*Emre dolduracak.*
