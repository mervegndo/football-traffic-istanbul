# Maç günü araç sayısı (keşifsel)

Bu dosya `python src/model_vehicles.py` ile otomatik üretilir.

## 1. Kısa özet

- Model, örneklem ve kontrol günleri M1 ile aynı (276 maç, 82.389 satır); yalnızca sonuç değişkeni log(araç sayısı).
- Kontrol: aynı tablodaki hız modeli maç sonrası -10,52 % veriyor (M1 raporundaki değerle aynı olmalı).
- Maç sonrası saatlerde araç sayısı kontrol günlerine göre **10,6 %** [%95 GA 7,8; 13,5], Holm p <0,0001: araç sayısı anlamlı biçimde artıyor.
- Yorum: hız düşerken araç sayısı artıyor. Bu, yavaşlamanın büyük ölçüde **talep artışından** (maça gelen/giden araçlar) kaynaklandığıyla tutarlı.
- Araç sayısı gerçek trafik hacmi değil, göreli bir göstergedir. Sonuç keşifseldir.

## 2. Pencere sonuçları (M1 yapısı)

| Pencere | Hız etkisi % [%95 GA] | Hız Holm p (tek yönlü) | Araç sayısı etkisi % [%95 GA] | Araç Holm p (iki yönlü) |
|---|---|---|---|---|
| Maç öncesi (−3..−1) | -4,95 [-6,04; -3,85] | <0,0001 | -2,18 [-4,60; 0,29] | 0,1671 |
| Maç sırası (0..+1) | -3,38 [-4,35; -2,40] | <0,0001 | -1,06 [-3,35; 1,28] | 0,3706 |
| Maç sonrası (+2..+3) | -10,52 [-11,99; -9,03] | <0,0001 | 10,61 [7,76; 13,55] | <0,0001 |

![Hız ve araç sayısı](figures/model_vehicles.png)

## 3. Saat saat (olay çalışması)

| rel_hour | -6 | -5 | -4 | -3 | -2 | -1 | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Hız (%) | -1,1 | -2,1 | -3,6 | -3,8 | -4,5 | -6,1 | -3,3 | -3,1 | -12,8 | -7,4 | -2,2 | -0,4 | 0,2 |
| Araç sayısı (%) | 1,8 | 2,8 | 0,2 | -1,9 | -4,2 | -1,3 | -2,0 | -0,8 | 12,4 | 7,2 | 8,8 | 2,7 | 3,0 |

## 4. Stadyumlara göre (maç sonrası, +2..+3)

| Stadyum | Hız % [%95 GA] | Araç sayısı % [%95 GA] |
|---|---|---|
| Kadıköy (FB) | -14,8 [-17,2; -12,3] | 21,1 [15,0; 27,4] |
| Beşiktaş (BJK) | -14,4 [-16,9; -11,8] | 3,1 [-2,2; 8,8] |
| Seyrantepe (GS) | -20,4 [-23,6; -17,0] | 26,0 [19,4; 32,9] |
| Başakşehir (IBFK) | -0,2 [-1,6; 1,2] | 2,7 [-2,1; 7,7] |
| Kasımpaşa (KAS) | -1,3 [-3,2; 0,6] | 2,1 [-3,4; 7,9] |

## 5. Sınırlılıklar

- NUMBER_OF_VEHICLES, İBB'nin o hücrede o saatte ölçtüğü farklı araç sayısı; ölçüm kaynağının kapsamı (ör. bağlantılı araç oranı) zamanla değişebilir. Sabit etkiler aynı maçın yakın haftalarını karşılaştırdığı için yavaş değişen kapsam farkları büyük ölçüde dengelenir.
- Hız ve araç sayısı aynı ölçümden geldiği için birbirinden bağımsız iki kanıt değil.
- Yorum (talep artışı / tıkanık rejim) gözlemsel ve keşifseldir.

## 6. Yeniden üretim

```powershell
.\.venv\Scripts\python.exe src/model_vehicles.py
```

Sürümler: {"python": "3.13.14", "pandas": "3.1.1", "statsmodels": "0.15.0"}.