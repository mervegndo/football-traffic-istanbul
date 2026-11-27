# Makine öğrenmesi: maç bilgisi trafik tahminini ne kadar iyileştiriyor?

Bu dosya `python src/ml_predict.py` ile otomatik üretilir. Sade anlatım: [docs/KOD_ACIKLAMA_ml_predict.md](../docs/KOD_ACIKLAMA_ml_predict.md).

## 1. Kısa özet

- Maç takvimini bilen LightGBM, maç saatlerinde (-3..+3) hız tahmin hatasını (MAE) 3,61 km/s'den 2,35 km/s'ye indiriyor (%35,0 azalma). Maç sonrası saatlerde (+2..+3) azalma %41,4 (5,91 → 3,46 km/s).
- Maç başına eşleştirilmiş karşılaştırma: 176 test maçının %76'ünde hata azaldı; ortalama kazanç 1,26 km/s [bootstrap %95 GA 1,01; 1,53], Wilcoxon p <0,0001.
- Tüm saatlerde fark küçük (MAE 1,536 → 1,511), çünkü maç saatleri verinin %1,5'i. Yani maç bilgisi genel tahmini bozmadan, tam ihtiyaç olan saatlerde düzeltiyor.
- LightGBM tarihsel ortalamaya göre bütün saatlerde çok daha iyi (MAE 2,26 → 1,51 km/s). Tüm saatlerde R² her modelde 0,97'nin üstünde, çünkü stadyumlar arası hız farkı çok büyük (Başakşehir otoyolu ~85 km/s, Kadıköy ~30 km/s); bu yüzden karşılaştırmada MAE'ye bakıyoruz.
- SHAP (modelin iç açıklaması) maç özelliklerinin katkısını saat saat gösteriyor. Şekli, regresyondaki olay çalışmasıyla aynı: en büyük düşüş maç sonrasında (+2). İki bağımsız yöntem aynı sonuca varıyor.

## 2. Kurulum

- Birim: stadyum × saat. 5 stadyum. 2020-08 .. 2025-01 (187.703 saat; hücre kapsamı ≥ %80). Hedef: halka 0-1 ortalama hız (km/s).
- Yıllara göre ileri doğrulama (rolling origin): Kat 1 eğitim 2020-08..2022, test 2023; Kat 2 eğitim 2020-08..2023, test 2024-01..2025-01. Test verisi eğitimde hiç görülmüyor; erken durdurma eğitimin son %10'unda.
- Temel özellikler (iki LightGBM'de ortak): Stadyum, Saat, Hafta günü, Ay, Hafta sonu, Zaman eğilimi, Resmi tatil, Arife, Okul tatili, Ramazan, İftar saati, İftardan önceki saat, Sokağa çıkma kısıtı, Sıcaklık, Yağış, Rüzgâr, Kar, 24 saat önceki hız, 1 hafta önceki hız, Son 4 hafta medyanı.
- Maç özellikleri (yalnızca 'LightGBM + maç bilgisi'): Maç var mı, Başlamaya göre saat, Derbi, Seyirci var mı, Başlama saati, Stadyumda başka etkinlik.
- 1 saat önceki hız bilerek kullanılmadı: maç anında maçın etkisini zaten içerir ve 'bir gün önceden planlama' senaryosuna uymaz. 24 saat ve 1 hafta önceki hızlar kullanılabilir bilgilerdir.
- LightGBM ayarları sabit (ayar araması yok, aşırı uyum riskini azaltmak için): learning_rate 0.05, num_leaves 63, amaç fonksiyonu L1 (MAE).

## 3. Sonuçlar

### Hata tablosu (iki test yılı birlikte)

| Model | Tüm saatler | Maçsız saatler | Maç penceresi (-3..+3) | Maç sonrası (+2..+3) |
|---|---|---|---|---|
| B0 tarihsel ortalama | MAE 2,26 / RMSE 3,22 | MAE 2,22 / RMSE 3,14 | MAE 4,68 / RMSE 6,36 | MAE 6,73 / RMSE 8,71 |
| B1 geçen hafta aynı saat | MAE 2,10 / RMSE 3,27 | MAE 2,08 / RMSE 3,22 | MAE 3,97 / RMSE 5,85 | MAE 5,93 / RMSE 8,21 |
| LightGBM, maç bilgisi yok | MAE 1,54 / RMSE 2,36 | MAE 1,50 / RMSE 2,27 | MAE 3,61 / RMSE 5,57 | MAE 5,91 / RMSE 8,41 |
| LightGBM + maç bilgisi | MAE 1,51 / RMSE 2,28 | MAE 1,50 / RMSE 2,25 | MAE 2,35 / RMSE 3,50 | MAE 3,46 / RMSE 4,93 |

![MAE](figures/ml_mae.png)

### Yıllara göre (her kat ayrı)

| Kat | Alt küme | Maç bilgisi yok MAE | + maç bilgisi MAE | Azalma |
|---|---|---|---|---|
| Kat 1 (test 2023) | Maç penceresi (-3..+3) | 3,84 | 2,74 | %28,7 |
| Kat 1 (test 2023) | Maç sonrası (+2..+3) | 6,25 | 4,33 | %30,6 |
| Kat 2 (test 2024-01..2025-01) | Maç penceresi (-3..+3) | 3,41 | 1,99 | %41,6 |
| Kat 2 (test 2024-01..2025-01) | Maç sonrası (+2..+3) | 5,60 | 2,68 | %52,2 |

İki yılda da iyileşme var: sonuç tek bir yıla bağlı değil.

### Maç başına karşılaştırma

| Grup | Maç | MAE yok | MAE + maç | Kazanç (km/s) [%95 GA] | Hata azalan maç | Wilcoxon p |
|---|---|---|---|---|---|---|
| Tümü | 176 | 3,61 | 2,35 | 1,26 [1,01; 1,53] | %76 | <0,0001 |
| Kadıköy (FB) | 34 | 4,30 | 2,25 | 2,05 [1,78; 2,33] | %100 | <0,0001 |
| Beşiktaş (BJK) | 34 | 2,07 | 1,64 | 0,43 [0,30; 0,57] | %88 | <0,0001 |
| Seyrantepe (GS) | 40 | 8,06 | 4,59 | 3,48 [2,92; 4,06] | %95 | <0,0001 |
| Başakşehir (IBFK) | 32 | 1,64 | 1,65 | -0,01 [-0,08; 0,06] | %41 | 0,5037 |
| Kasımpaşa (KAS) | 36 | 1,21 | 1,24 | -0,03 [-0,21; 0,15] | %53 | 0,5155 |

![Maç başına kazanç](figures/ml_per_match_gain.png)

- Kazanç en çok Kadıköy ve Seyrantepe'de: regresyonda etkinin en büyük olduğu stadyumlar. Başakşehir ve Kasımpaşa'da etki küçük olduğu için maç bilgisinin ekleyeceği bir şey de az.

### Örnek maç: Galatasaray – Si̇ltaş Yapi Pendi̇kspor Futbol, 21.04.2024 19:00

![Örnek maç](figures/ml_example_match.png)

Maç bilgisi olmayan model maç sonrasındaki çöküşü göremiyor; maç bilgisi olan model yakalıyor.

## 4. Yorumlama (SHAP)

SHAP her tahmini 'ortalama tahmin + her özelliğin katkısı' olarak böler (LightGBM'in kendi TreeSHAP hesabı, `pred_contrib=True`). Aşağıda maç özelliklerinin toplam katkısı, başlamaya göre saat:

| rel_hour | -6 | -5 | -4 | -3 | -2 | -1 | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Katkı (km/s) | -0,60 | -0,65 | -1,00 | -1,16 | -1,23 | -1,32 | -1,16 | -1,26 | -2,55 | -1,99 | -0,81 | -0,43 | -0,22 |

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

Sürümler: {"python": "3.13.14", "lightgbm": "4.7.0", "pandas": "3.1.1", "numpy": "2.5.4"}. Ağaç sayıları: {"Kat 1 (test 2023)|MLB": 719, "Kat 1 (test 2023)|MLM": 708, "Kat 2 (test 2024-01..2025-01)|MLB": 652, "Kat 2 (test 2024-01..2025-01)|MLM": 1000}.