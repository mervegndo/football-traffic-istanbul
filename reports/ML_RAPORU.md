# Makine öğrenmesi: maç bilgisi trafik tahminini ne kadar iyileştiriyor?

Bu dosya `python src/ml_predict.py` ile otomatik üretilir. Sade anlatım: [docs/KOD_ACIKLAMA_ml_predict.md](../docs/KOD_ACIKLAMA_ml_predict.md).

## 1. Kısa özet

- Maç takvimini bilen LightGBM, maç saatlerinde (-3..+3) hız tahmin hatasını (MAE) 3,67 km/s'den 2,35 km/s'ye indiriyor (%36,0 azalma). Maç sonrası saatlerde (+2..+3) azalma %39,4 (5,78 → 3,50 km/s).
- Maç başına eşleştirilmiş karşılaştırma: 176 test maçının %83'ünde hata azaldı; ortalama kazanç 1,32 km/s [bootstrap %95 GA 1,08; 1,59], Wilcoxon p <0,0001.
- Tüm saatlerde fark küçük (MAE 1,654 → 1,607), çünkü maç saatleri verinin %1,5'i. Yani maç bilgisi genel tahmini bozmadan, tam ihtiyaç olan saatlerde düzeltiyor.
- LightGBM tarihsel ortalamaya göre bütün saatlerde çok daha iyi (MAE 2,39 → 1,61 km/s). Tüm saatlerde R² her modelde 0,97'nin üstünde, çünkü stadyumlar arası hız farkı çok büyük (Başakşehir otoyolu ~85 km/s, Kadıköy ~30 km/s); bu yüzden karşılaştırmada MAE'ye bakıyoruz.
- SHAP (modelin iç açıklaması) maç özelliklerinin katkısını saat saat gösteriyor. Şekli, regresyondaki olay çalışmasıyla aynı: en büyük düşüş maç sonrasında (+2). İki bağımsız yöntem aynı sonuca varıyor.

## 2. Kurulum

- Birim: stadyum × saat. 5 stadyum. 2020-08 .. 2025-01 (187.654 saat; hücre kapsamı ≥ %80). Hedef: halka 0-1 ortalama hız (km/s).
- Yıllara göre ileri doğrulama (rolling origin): Kat 1 eğitim 2020-08..2022, test 2023; Kat 2 eğitim 2020-08..2023, test 2024-01..2025-01. Test verisi eğitimde hiç görülmüyor; erken durdurma eğitimin son %10'unda.
- Temel özellikler (iki LightGBM'de ortak): Stadyum, Saat, Hafta günü, Ay, Hafta sonu, Zaman eğilimi, Resmi tatil, Arife, Okul tatili, Ramazan, İftar saati, İftardan önceki saat, Sokağa çıkma kısıtı, Sıcaklık, Yağış, Rüzgâr, Kar, 24 saat önceki hız, 1 hafta önceki hız, Son 4 hafta medyanı.
- Maç özellikleri (yalnızca 'LightGBM + maç bilgisi'): Maç var mı, Başlamaya göre saat, Derbi, Seyirci var mı, Başlama saati, Stadyumda başka etkinlik.
- 1 saat önceki hız bilerek kullanılmadı: maç anında maçın etkisini zaten içerir ve 'bir gün önceden planlama' senaryosuna uymaz. 24 saat ve 1 hafta önceki hızlar kullanılabilir bilgilerdir.
- LightGBM ayarları sabit (ayar araması yok, aşırı uyum riskini azaltmak için): learning_rate 0.05, num_leaves 63, amaç fonksiyonu L1 (MAE).

## 3. Sonuçlar

### Hata tablosu (iki test yılı birlikte)

| Model | Tüm saatler | Maçsız saatler | Maç penceresi (-3..+3) | Maç sonrası (+2..+3) |
|---|---|---|---|---|
| B0 tarihsel ortalama | MAE 2,39 / RMSE 3,32 | MAE 2,35 / RMSE 3,25 | MAE 4,67 / RMSE 6,35 | MAE 6,51 / RMSE 8,60 |
| B1 geçen hafta aynı saat | MAE 2,24 / RMSE 3,40 | MAE 2,22 / RMSE 3,36 | MAE 4,00 / RMSE 5,86 | MAE 5,84 / RMSE 8,17 |
| LightGBM, maç bilgisi yok | MAE 1,65 / RMSE 2,48 | MAE 1,62 / RMSE 2,40 | MAE 3,67 / RMSE 5,59 | MAE 5,78 / RMSE 8,29 |
| LightGBM + maç bilgisi | MAE 1,61 / RMSE 2,39 | MAE 1,60 / RMSE 2,37 | MAE 2,35 / RMSE 3,46 | MAE 3,50 / RMSE 4,95 |

![MAE](figures/ml_mae.png)

### Yıllara göre (her kat ayrı)

| Kat | Alt küme | Maç bilgisi yok MAE | + maç bilgisi MAE | Azalma |
|---|---|---|---|---|
| Kat 1 (test 2023) | Maç penceresi (-3..+3) | 3,95 | 2,67 | %32,5 |
| Kat 1 (test 2023) | Maç sonrası (+2..+3) | 6,09 | 4,24 | %30,4 |
| Kat 2 (test 2024-01..2025-01) | Maç penceresi (-3..+3) | 3,41 | 2,06 | %39,6 |
| Kat 2 (test 2024-01..2025-01) | Maç sonrası (+2..+3) | 5,50 | 2,83 | %48,5 |

İki yılda da iyileşme var: sonuç tek bir yıla bağlı değil.

### Maç başına karşılaştırma

| Grup | Maç | MAE yok | MAE + maç | Kazanç (km/s) [%95 GA] | Hata azalan maç | Wilcoxon p |
|---|---|---|---|---|---|---|
| Tümü | 176 | 3,66 | 2,34 | 1,32 [1,08; 1,59] | %83 | <0,0001 |
| Kadıköy (FB) | 34 | 4,46 | 2,30 | 2,16 [1,96; 2,36] | %100 | <0,0001 |
| Beşiktaş (BJK) | 34 | 2,14 | 1,81 | 0,33 [0,18; 0,48] | %82 | <0,0001 |
| Seyrantepe (GS) | 40 | 8,07 | 4,54 | 3,53 [2,98; 4,10] | %98 | <0,0001 |
| Başakşehir (IBFK) | 32 | 1,67 | 1,62 | 0,06 [-0,01; 0,12] | %69 | 0,0693 |
| Kasımpaşa (KAS) | 36 | 1,23 | 1,10 | 0,13 [-0,09; 0,34] | %64 | 0,1102 |

![Maç başına kazanç](figures/ml_per_match_gain.png)

- Kazanç en çok Kadıköy ve Seyrantepe'de: regresyonda etkinin en büyük olduğu stadyumlar. Başakşehir ve Kasımpaşa'da etki küçük olduğu için maç bilgisinin ekleyeceği bir şey de az.

### Örnek maç: Galatasaray – Si̇ltaş Yapi Pendi̇kspor Futbol, 21.04.2024 19:00

![Örnek maç](figures/ml_example_match.png)

Maç bilgisi olmayan model maç sonrasındaki çöküşü göremiyor; maç bilgisi olan model yakalıyor.

## 4. Yorumlama (SHAP)

SHAP her tahmini 'ortalama tahmin + her özelliğin katkısı' olarak böler (LightGBM'in kendi TreeSHAP hesabı, `pred_contrib=True`). Aşağıda maç özelliklerinin toplam katkısı, başlamaya göre saat:

| rel_hour | -6 | -5 | -4 | -3 | -2 | -1 | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Katkı (km/s) | -0,62 | -0,62 | -0,99 | -1,10 | -1,19 | -1,29 | -1,04 | -1,16 | -2,20 | -1,63 | -0,71 | -0,31 | -0,18 |

![SHAP ve olay çalışması](figures/ml_shap_vs_event_study.png)

![SHAP önem](figures/ml_shap_importance.png)

- Sol şekil ML'in, sağ şekil ekonometrik modelin cevabı. Birimler farklı (km/s ve %) ama şekil aynı: maç öncesi kademeli düşüş, maç sırasında kısmi toparlanma, +2'de en dip, +4'ten sonra sıfır.
- ML nedensellik iddia etmez: SHAP 'model bu özelliği nasıl kullandı' der. Nedensel yorum için M1 (kontrol günleri + sabit etkiler) esas; ML onu bağımsız bir yöntemle destekliyor ve pratik bir kullanım (tahmin) gösteriyor.

## 5. Sınırlılıklar

- Tek hedef: stadyum çevresi ortalama hız. Hücre düzeyinde ya da şehir geneli tahmin denenmedi.
- Hava verisi gerçekleşen değer (tahmin değil); gerçek bir sistemde hava tahmini kullanılırdı, hata biraz artar.
- Hiperparametre araması yapılmadı. Yapılsa her iki model de biraz iyileşebilir; karşılaştırma adil kalır çünkü ikisi aynı ayarları kullanıyor.
- 2020-21 seyircisiz sezon eğitimde var; model 'seyirci var mı' özelliğiyle bunu ayırabiliyor.

## 6. Yeniden üretim

```powershell
.\.venv\Scripts\python.exe src/ml_predict.py
```

Sürümler: {"python": "3.13.18", "lightgbm": "4.7.0", "pandas": "3.1.1", "numpy": "2.5.4"}. Ağaç sayıları: {"Kat 1 (test 2023)|MLB": 770, "Kat 1 (test 2023)|MLM": 744, "Kat 2 (test 2024-01..2025-01)|MLB": 507, "Kat 2 (test 2024-01..2025-01)|MLM": 515}.