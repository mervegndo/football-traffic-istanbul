# LightGBM için zaman sıralı ayar araması

Bu dosya `python src/ml_tune.py` ile otomatik üretilir.

## 1. Kısa özet

- 12 aday ayar, her dış katın eğitim döneminin son 8 ayındaki iki iç blokta denendi (test yılı hiç kullanılmadı).
- Seçilen ayarla 'LightGBM + maç bilgisi' tüm test saatlerinde MAE 1,511 → 1,508, maç saatlerinde (-3..+3) 2,35 → 2,42 km/s.
- Fark küçük (tüm saatlerde %-0,2): varsayılan sabit ayarlar zaten iyi bir noktadaymış. Ana sonuçlar (ML_RAPORU.md) ayar seçimine duyarlı değil.
- Maç bilgisinin maç saatlerindeki kazancı: varsayılan ayarlarla 1,27 km/s, seçilen ayarlarla 1,15 km/s. Ana bulgu ayar seçimine bağlı değil.

## 2. Arama uzayı

| Ayar | Denenen değerler | Varsayılan (ml_predict.py) |
|---|---|---|
| `num_leaves` | 15, 31, 63, 127 | 63 |
| `learning_rate` | 0.02, 0.05, 0.1 | 0.05 |
| `min_data_in_leaf` | 20, 40, 100, 200 | 40 |
| `feature_fraction` | 0.7, 0.9, 1.0 | 0.9 |
| `lambda_l2` | 0.0, 1.0, 10.0 | 1.0 |

Sabit kalanlar: amaç fonksiyonu L1 (MAE), bagging_fraction 0.9, en çok 1000 ağaç + erken durdurma (100 tur).

## 3. Seçilen ayarlar

| Dış kat | Seçilen aday | `num_leaves` | `learning_rate` | `min_data_in_leaf` | `feature_fraction` | `lambda_l2` |
|---|---|---|---|---|---|---|
| Kat 1 (test 2023) | 5 | 127 | 0.1 | 40 | 0.9 | 1.0 |
| Kat 2 (test 2024-01..2025-01) | 5 | 127 | 0.1 | 40 | 0.9 | 1.0 |

### İç doğrulama puanları (düşük = iyi)

| Dış kat | Aday | `num_leaves` | `learning_rate` | `min_data_in_leaf` | `feature_fraction` | `lambda_l2` | İç MAE | Ortalama ağaç |
|---|---|---|---|---|---|---|---|---|
| Kat 1 (test 2023) | 5 | 127 | 0.1 | 40 | 0.9 | 1.0 | 1,4979 | 94 |
| Kat 1 (test 2023) | 6 | 63 | 0.02 | 40 | 0.7 | 10.0 | 1,5041 | 492 |
| Kat 1 (test 2023) | 10 | 127 | 0.1 | 40 | 0.7 | 1.0 | 1,5127 | 106 |
| Kat 1 (test 2023) | 1 | 63 | 0.05 | 100 | 0.9 | 0.0 | 1,5138 | 223 |
| Kat 1 (test 2023) | 11 | 63 | 0.05 | 200 | 1.0 | 0.0 | 1,5159 | 314 |
| Kat 1 (test 2023) | 0 (varsayılan) | 63 | 0.05 | 40 | 0.9 | 1.0 | 1,5191 | 186 |
| Kat 1 (test 2023) | 8 | 63 | 0.02 | 200 | 0.9 | 1.0 | 1,5208 | 398 |
| Kat 1 (test 2023) | 9 | 31 | 0.05 | 20 | 0.9 | 0.0 | 1,5276 | 388 |
| Kat 1 (test 2023) | 2 | 15 | 0.05 | 40 | 1.0 | 10.0 | 1,5409 | 502 |
| Kat 1 (test 2023) | 4 | 15 | 0.1 | 100 | 0.7 | 1.0 | 1,5413 | 420 |
| Kat 1 (test 2023) | 3 | 15 | 0.05 | 200 | 0.9 | 0.0 | 1,5625 | 472 |
| Kat 1 (test 2023) | 7 | 15 | 0.05 | 100 | 1.0 | 0.0 | 1,5644 | 229 |
| Kat 2 (test 2024-01..2025-01) | 5 | 127 | 0.1 | 40 | 0.9 | 1.0 | 1,5804 | 228 |
| Kat 2 (test 2024-01..2025-01) | 11 | 63 | 0.05 | 200 | 1.0 | 0.0 | 1,5879 | 543 |
| Kat 2 (test 2024-01..2025-01) | 0 (varsayılan) | 63 | 0.05 | 40 | 0.9 | 1.0 | 1,5911 | 467 |
| Kat 2 (test 2024-01..2025-01) | 1 | 63 | 0.05 | 100 | 0.9 | 0.0 | 1,5924 | 545 |
| Kat 2 (test 2024-01..2025-01) | 8 | 63 | 0.02 | 200 | 0.9 | 1.0 | 1,5931 | 628 |
| Kat 2 (test 2024-01..2025-01) | 6 | 63 | 0.02 | 40 | 0.7 | 10.0 | 1,6010 | 642 |
| Kat 2 (test 2024-01..2025-01) | 10 | 127 | 0.1 | 40 | 0.7 | 1.0 | 1,6126 | 291 |
| Kat 2 (test 2024-01..2025-01) | 9 | 31 | 0.05 | 20 | 0.9 | 0.0 | 1,6138 | 558 |
| Kat 2 (test 2024-01..2025-01) | 4 | 15 | 0.1 | 100 | 0.7 | 1.0 | 1,6296 | 532 |
| Kat 2 (test 2024-01..2025-01) | 2 | 15 | 0.05 | 40 | 1.0 | 10.0 | 1,6316 | 550 |
| Kat 2 (test 2024-01..2025-01) | 3 | 15 | 0.05 | 200 | 0.9 | 0.0 | 1,6326 | 568 |
| Kat 2 (test 2024-01..2025-01) | 7 | 15 | 0.05 | 100 | 1.0 | 0.0 | 1,6341 | 568 |

## 4. Test sonuçları (iki test yılı birlikte, MAE / RMSE km/s)

| Model | Tüm saatler | Maçsız saatler | Maç penceresi (-3..+3) | Maç sonrası (+2..+3) |
|---|---|---|---|---|
| LightGBM varsayılan, maç bilgisi yok | 1,54 / 2,36 | 1,50 / 2,27 | 3,61 / 5,57 | 5,91 / 8,41 |
| LightGBM varsayılan + maç bilgisi | 1,51 / 2,28 | 1,50 / 2,25 | 2,35 / 3,50 | 3,46 / 4,93 |
| LightGBM ayarlı, maç bilgisi yok | 1,54 / 2,36 | 1,50 / 2,27 | 3,56 / 5,50 | 5,85 / 8,30 |
| LightGBM ayarlı + maç bilgisi | 1,51 / 2,30 | 1,49 / 2,27 | 2,42 / 3,61 | 3,64 / 5,21 |

## 5. Neden iç içe (nested) doğrulama?

- Ayarları test yılına bakarak seçseydik test sonucu iyimser olurdu (test verisi modele 'sızardı'). Burada ayarlar yalnızca eğitim döneminin içindeki bloklarda seçiliyor.
- Bloklar zaman sırasıyla: model her zaman geçmişle eğitilip gelecekte deneniyor, gerçek kullanıma uygun.
- Random search, tam ızgaraya göre çok daha az denemeyle iyi ayar bulmanın standart yolu.

## 6. Yeniden üretim

```powershell
.\.venv\Scripts\python.exe src/ml_predict.py
.\.venv\Scripts\python.exe src/ml_tune.py
```

Sürümler: {"python": "3.13.14", "lightgbm": "4.7.0", "pandas": "3.1.1"}.