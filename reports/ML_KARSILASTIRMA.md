# Farklı ML yöntemlerinin karşılaştırılması: Ridge, Random Forest, LightGBM

Bu dosya `python src/ml_compare.py` ile otomatik üretilir. LightGBM sonuçları `ml_predict.py`'den (`reports/ML_RAPORU.md`) gelir; buradaki satırlar, katlar ve test saatleri onunla birebir aynıdır.

## 1. Kısa özet

- Tüm test saatlerinde en düşük hata: **LightGBM + maç bilgisi** (MAE 1,511 km/s). Maç saatlerinde (-3..+3) en düşük hata: **LightGBM + maç bilgisi** (MAE 2,35 km/s).
- Maç bilgisi üç yöntemin hepsinde maç saatlerindeki hatayı azaltıyor: Ridge %21,2 (maç başına, %74 maçta iyileşme); Random Forest %6,1 (maç başına, %73 maçta iyileşme); LightGBM %35,0 (maç başına, %76 maçta iyileşme). Yani 'maç takvimi tahmini iyileştiriyor' sonucu tek bir algoritmaya bağlı değil.
- Maç bilgili yöntemlerin birbirine karşı eşleştirilmiş testi (aynı test maçları, Wilcoxon, Holm) bölüm 4'te.

## 2. Kurulum

- Veri, hedef, katlar ve özellikler `ML_RAPORU.md` bölüm 2 ile aynı (stadyum × saat, halka 0-1 ortalama hız; Kat 1 test 2023, Kat 2 test 2024-01..2025-01).
- **Ridge** (doğrusal + L2 cezası): ağaçlar etkileşimi kendisi öğrenir, doğrusal model öğrenemez. Bu yüzden stadyum × saat, stadyum × hafta günü ve ay 0/1 sütunları; maç modelinde ayrıca stadyum × göreli saat (−6..+6), seyirci × göreli saat, derbi × göreli saat ve 'stadyumda başka etkinlik' sütunları eklendi. Sütun sayısı: maç bilgisi yok 186, maç bilgisiyle 278. Sayısal değişkenler eğitim ortalaması/standart sapmasıyla ölçeklendi; eksik gecikmeli hız eğitim medyanıyla dolduruldu ve 'eksik' bayrağı eklendi.
- Ridge ceza katsayısı alpha [0.01, 0.1, 1.0, 10.0, 100.0, 1000.0] içinden, eğitimin zamanca son %10'undaki MAE'ye göre seçildi, sonra tüm eğitimde yeniden eğitildi (LightGBM'in erken durdurmasıyla aynı kural). Seçilen değerler: Kat 1 RIDGE_B: 100.0, Kat 1 RIDGE_M: 100.0, Kat 2 RIDGE_B: 0.01, Kat 2 RIDGE_M: 0.01.
- **Random Forest** (bagging): 300 ağaç, yaprakta en az 20 gözlem, her bölmede özelliklerin %50'i, her ağaç eğitimin %50'iyle. Ayar araması yok (LightGBM gibi). Özellikler LightGBM ile aynı.
- **LightGBM** (boosting): `ml_predict.py` ayarları, değişmedi.
- Kayıp fonksiyonları farklı: LightGBM L1 (MAE), Ridge ve Random Forest kare hata. Bu, ölçü MAE olduğu için LightGBM'e küçük bir avantaj sağlayabilir; sınırlılıklarda not edildi.

## 3. Hata tablosu (iki test yılı birlikte)

| Model | Tüm saatler | Maçsız saatler | Maç penceresi (-3..+3) | Maç sonrası (+2..+3) |
|---|---|---|---|---|
| B0 tarihsel ortalama | MAE 2,26 / RMSE 3,22 | MAE 2,22 / RMSE 3,14 | MAE 4,68 / RMSE 6,36 | MAE 6,73 / RMSE 8,71 |
| B1 geçen hafta aynı saat | MAE 2,10 / RMSE 3,27 | MAE 2,08 / RMSE 3,22 | MAE 3,97 / RMSE 5,85 | MAE 5,93 / RMSE 8,21 |
| Ridge, maç bilgisi yok | MAE 1,80 / RMSE 2,74 | MAE 1,78 / RMSE 2,68 | MAE 3,57 / RMSE 5,32 | MAE 5,73 / RMSE 7,93 |
| Ridge + maç bilgisi | MAE 1,79 / RMSE 2,71 | MAE 1,78 / RMSE 2,68 | MAE 2,81 / RMSE 4,10 | MAE 3,99 / RMSE 5,62 |
| Random Forest, maç bilgisi yok | MAE 1,58 / RMSE 2,48 | MAE 1,55 / RMSE 2,42 | MAE 3,25 / RMSE 4,98 | MAE 5,32 / RMSE 7,50 |
| Random Forest + maç bilgisi | MAE 1,57 / RMSE 2,46 | MAE 1,55 / RMSE 2,41 | MAE 3,05 / RMSE 4,67 | MAE 4,93 / RMSE 6,94 |
| LightGBM, maç bilgisi yok | MAE 1,54 / RMSE 2,36 | MAE 1,50 / RMSE 2,27 | MAE 3,61 / RMSE 5,57 | MAE 5,91 / RMSE 8,41 |
| LightGBM + maç bilgisi | **MAE 1,51 / RMSE 2,28** | **MAE 1,50 / RMSE 2,25** | **MAE 2,35 / RMSE 3,50** | **MAE 3,46 / RMSE 4,93** |

Kalın = o sütundaki en düşük MAE.

![ML karşılaştırma](figures/ml_compare.png)

### Yıllara göre, maç penceresi (-3..+3) MAE

| Yöntem | Kat 1 (test 2023): yok → + maç | Kat 2 (test 2024-01..2025-01): yok → + maç |
|---|---|---|
| Ridge | 3,59 → 3,11 (%13,5 azalma) | 3,55 → 2,54 (%28,6 azalma) |
| Random Forest | 3,40 → 3,35 (%1,5 azalma) | 3,12 → 2,78 (%10,7 azalma) |
| LightGBM | 3,84 → 2,74 (%28,7 azalma) | 3,41 → 1,99 (%41,6 azalma) |

## 4. Maç bazında karşılaştırma

Her test maçı için pencere (-3..+3) MAE'si hesaplandı (en az 4 saat; `ml_predict.py` ile aynı kural).

**(a) Maç bilgisinin kazancı, yönteme göre**

| Yöntem | Maç | MAE yok | MAE + maç | Kazanç km/s [%95 GA] | Kazanç % | Hata azalan maç | Wilcoxon p (tek yönlü) |
|---|---|---|---|---|---|---|---|
| Ridge | 176 | 3,56 | 2,81 | 0,75 [0,58; 0,93] | %21,2 | %74 | <0,0001 |
| Random Forest | 176 | 3,25 | 3,05 | 0,20 [0,15; 0,26] | %6,1 | %73 | <0,0001 |
| LightGBM | 176 | 3,61 | 2,35 | 1,26 [1,02; 1,52] | %35,0 | %76 | <0,0001 |

**(b) Maç bilgili yöntemler birbirine karşı** (fark = A'nın MAE'si − B'nin MAE'si; negatif = A daha iyi)

| A | B | Maç | Ortalama fark km/s [%95 GA] | A'nın daha iyi olduğu maç | Wilcoxon p (iki yönlü) | Holm p |
|---|---|---|---|---|---|---|
| Ridge + maç bilgisi | Random Forest + maç bilgisi | 176 | -0,24 [-0,41; -0,07] | %62 | 0,0001 | 0,0001 |
| Ridge + maç bilgisi | LightGBM + maç bilgisi | 176 | 0,46 [0,30; 0,64] | %35 | <0,0001 | <0,0001 |
| Random Forest + maç bilgisi | LightGBM + maç bilgisi | 176 | 0,70 [0,53; 0,88] | %26 | <0,0001 | <0,0001 |

## 5. Yorum için notlar

- Doğrusal model (Ridge) etkileşimleri elle verildiğinde maç etkisini yakalayabiliyor; ağaç modelleri aynı bilgiyi ham özelliklerden kendileri öğreniyor. Fark, yöntemin esnekliğinden geliyor.
- Boosting (LightGBM) ve bagging (Random Forest) aynı ağaç fikrini farklı biçimde birleştirir: bagging bağımsız ağaçların ortalamasını alır (varyansı azaltır), boosting ağaçları sırayla ekleyip önceki hataları düzeltir (yanlılığı azaltır).
- Nedensel yorum yine M1 regresyonuna aittir; bu karşılaştırma yalnızca tahmin başarısını ölçer.

## 6. Sınırlılıklar

- Hiperparametre araması yalnızca Ridge'in alpha değeri için yapıldı; Random Forest ve LightGBM sabit ayarlı.
- Kayıp fonksiyonları farklı (L1 ve kare hata).
- Hava verisi gerçekleşen değer; gerçek bir tahmin sisteminde hava tahmini kullanılırdı.

## 7. Yeniden üretim

```powershell
.\.venv\Scripts\python.exe src/ml_predict.py
.\.venv\Scripts\python.exe src/ml_compare.py
```

Sürümler: {"python": "3.13.14", "scikit-learn": "1.9.1", "pandas": "3.1.1", "numpy": "2.5.4"}. Eğitim süreleri (sn): {"Kat 1 (test 2023)|RIDGE_B": 2.2, "Kat 1 (test 2023)|RF_B": 4.3, "Kat 1 (test 2023)|RIDGE_M": 2.6, "Kat 1 (test 2023)|RF_M": 4.3, "Kat 2 (test 2024-01..2025-01)|RIDGE_B": 2.2, "Kat 2 (test 2024-01..2025-01)|RF_B": 5.4, "Kat 2 (test 2024-01..2025-01)|RIDGE_M": 3.4, "Kat 2 (test 2024-01..2025-01)|RF_M": 6.2}.