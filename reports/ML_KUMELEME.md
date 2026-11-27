# Maç tipleri: saatlik hız eğrilerinin kümelenmesi (denetimsiz öğrenme)

`src/ml_cluster.py` tarafından üretildi.

## Veri ve yöntem

- H1 örneklemindeki 283 maçtan, -6..+6 saatlerinin hepsi olan **251** maç. Her maç 13 sayılık bir eğri: her saatte maç günü hızının kontrol günlerine göre farkı (%), halka 0-1.
- k-ortalamalar (50 başlangıç). Ana çözüm k = 3: k = 2 sadece etkili / etkisiz ayrımı yapıyor; k = 3 iki farklı etki biçimini ayıran en küçük k (karar önceden sabit).
- Sağlamlık: aynı k ile Ward hiyerarşik kümeleme (ARI) ve 200 tekrarlı bootstrap kararlılığı (ARI).

## k seçimi

| k | Siluet | Ward ile uyum (ARI) | Bootstrap kararlılığı (ARI) | Küme boyutları |
|---|---|---|---|---|
| 2 | 0,352 | 0,88 | 0,95 | 148 / 103 |
| 3 (ana) | 0,294 | 0,71 | 0,77 | 145 / 72 / 34 |
| 4 | 0,288 | 0,67 | 0,75 | 129 / 71 / 34 / 17 |
| 5 | 0,282 | 0,67 | 0,73 | 127 / 70 / 27 / 17 / 10 |
| 6 | 0,262 | 0,74 | 0,70 | 123 / 41 / 30 / 24 / 23 / 10 |

## Kümeler

| Küme | Maç | Maç öncesi | Maç sırasında | Maç sonrası | En derin saat | Toparlanma | GS / FB / BJK / KAS / IBFK | Seyircili | Derbi | Hafta sonu | Başlama saati (medyan) | Seyirci (medyan, n) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 145 | %1,1 | %1,3 | %-1,5 | +2 (%-2,3) | - | 17 / 15 / 20 / 37 / 56 | %62 | %3 | %55 | 19 | 2.073 (47) |
| 2 | 72 | %-10,1 | %-7,8 | %-16,7 | +2 (%-24,0) | +4 | 11 / 27 / 26 / 8 / 0 | %96 | %10 | %46 | 20 | 37.006 (50) |
| 3 | 34 | %-12,0 | %-13,9 | %-29,0 | +3 (%-32,5) | +6 | 20 / 5 / 7 / 1 / 1 | %97 | %9 | %74 | 20 | 43.153 (32) |

Toparlanma: en derin saatten sonra küme ortalamasının tekrar %-5'in üstüne çıktığı ilk saat.

Küme ile maç özellikleri arasındaki ilişki:

| Özellik | Test | p |
|---|---|---|
| Stadyum | ki-kare | < 0,0001 |
| Seyircili mi | ki-kare | < 0,0001 |
| Derbi | ki-kare (en küçük beklenen hücre 2,0) | 0,140 |
| Hafta sonu | ki-kare | 0,028 |
| Başlama saati | Kruskal-Wallis | < 0,0001 |
| Seyirci sayısı | Kruskal-Wallis | < 0,0001 |

## Maç öncesi bilgiyle küme tahmini

| Model | Doğruluk | Makro F1 |
|---|---|---|
| Lojistik regresyon | %79,6 (±4,6) | 0,724 (±0,069) |
| Çoğunluk sınıfı | %57,8 (±0,5) | 0,244 (±0,001) |

5 katlı tabakalı çapraz doğrulama, 20 tekrar. Özellikler: stadyum, seyircili mi, derbi, hafta sonu, başlama saati.

![Maç tipleri](figures/ml_kumeleme.png)

## Yorum

- Küme 1 (145 maç): trafikte belirgin bir iz bırakmayan maçlar (maç sonrası %-1,5). Bu kümenin 93 maçı KAS ya da IBFK'da; seyircisiz 59 maçtan 55 tanesi de bu kümede.
- Küme 2 (72 maç): maç öncesi %-10,1, maç sonrası %-16,7; en derin nokta +2. saatte %-24,0, toparlanma +4. saatte. En çok FB (27 maç), hafta sonu oranı %46.
- Küme 3 (34 maç): maç öncesi %-12,0, maç sonrası %-29,0; en derin nokta +3. saatte %-32,5, toparlanma +6. saatte. En çok GS (20 maç), hafta sonu oranı %74.
- Maç öncesi bilgiler kümeyi çoğunluk kıyasından iyi tahmin ediyor (doğruluk %79,6 ve %57,8): trafik yöneticisi hangi maçın ağır tipte olacağını önceden kestirebilir.
- Sınır: kümeler tanımlayıcıdır, nedensel değildir; k seçimi yargı içerir (tablo yukarıda).
