# Ek analizler: mesafe, seyirci, maç sonucu, permütasyon testi

Bu dosya `python src/model_extensions.py` ile otomatik üretilir. Ana model (M1) değişmedi; buradaki analizler aynı veriyi ve aynı sabit etkili modeli kullanıyor. Sade anlatım: [docs/KOD_ACIKLAMA_model_extensions.md](../docs/KOD_ACIKLAMA_model_extensions.md). Hepsi keşifseldir (H1 tek birincil hipotez, KARARLAR.md).

## 1. Kısa özet

- **Mesafe:** Etki stadyuma yaklaştıkça büyüyor. Maç sonrası düşüş 1 km içindeki hücrelerde -13,8 %, 1-2 km'de -3,4 %. Stadyumdan her 1 km uzaklaşmada maç sonrası etki 6,3 puan küçülüyor (otoyol hücreleri ayrıca kontrol edilerek; p <0,0001).
- **Seyirci (doz-etki):** Aynı stadyumun kendi maçları arasında bile, 10.000 kişi daha kalabalık maçlarda maç sonrası hız düşüşü 5,7 puan daha büyük (p <0,0001; 148 seyircili maç). Etkinin maça gelen kalabalıkla birlikte büyümesi, yavaşlamanın gerçekten maçtan kaynaklandığına dair güçlü bir işaret.
- **Maç sonucu:** Stadyum ve hafta sonu sabit tutulunca kazanma/kaybetme maç sonrası trafiği anlamlı değiştirmiyor. Ham karşılaştırmadaki 'kazanılan maçlarda daha fazla yavaşlama' görüntüsü, büyük takımların evde daha sık kazanmasından geliyor (karıştırıcı). Derbilerde maç sonrası düşüş 7,6 puan daha büyük (p 0,0023, BH q 0,021): 'olası' düzeyinde.
- **Permütasyon testi:** 2000 rastgele etiketlemede gerçek etki kadar büyük bir düşüş hiç çıkmadı (üç pencerede de p = 0,0005, yani en küçük olası değer). Sonuç standart hataya veya normal dağılım varsayımına bağlı değil.

## 2. Mesafeye göre etki (E2)

Halka 0, 1 ve 2'deki 101 hücre kullanıldı (ortak BJK-KAS hücreleri her stadyumda ayrı sayılır). Uzaklık hücre merkezinden stadyuma (km). 22 hücre otoyol (gece 02-05 medyan hızı > 60 km/s).

### Mesafe bantları (otoyol hücreleri hariç)

| Bant | Hücre | Maç öncesi | Maç sırası | Maç sonrası |
|---|---|---|---|---|
| <1 km | 20 | -9,1 [-10,5; -7,7] | -5,1 [-6,2; -4,0] | -13,8 [-15,3; -12,2] |
| 1-2 km | 44 | -3,4 [-4,2; -2,5] | -0,6 [-1,3; 0,2] | -3,4 [-4,1; -2,6] |
| 2+ km | 15 | -0,8 [-2,0; 0,3] | -0,4 [-1,5; 0,7] | -3,1 [-4,3; -1,9] |

![Mesafe bantları](figures/ext_distance_bands.png)

### Km başına eğim

Model: her stadyumun kendi pencere etkisi + ortak bir 'km başına değişim' terimi. Pozitif eğim = uzaklaştıkça düşüş küçülüyor (yüzde puan / km).

| Model | Terim | Maç öncesi | Maç sırası | Maç sonrası |
|---|---|---|---|---|
| Sadece mesafe | km başına | 2,95 [2,19; 3,71] | 3,09 [2,46; 3,71] | 6,36 [5,48; 7,24] |
| Mesafe + otoyol | km başına | 3,10 [2,38; 3,83] | 3,06 [2,44; 3,68] | 6,26 [5,37; 7,15] |
| Mesafe + otoyol | otoyol hücresi | 3,56 [1,44; 5,69] | -0,59 [-1,74; 0,56] | -2,43 [-4,23; -0,63] |

- Otoyol kontrolü eğimi neredeyse hiç değiştirmiyor: uzaklık etkisi 'uzak hücreler otoyol' olduğu için değil.
- 2+ km bandında maç sonrası etki hâlâ sıfırdan farklı: dağılan kalabalık stadyumdan birkaç km uzağa kadar hissediliyor.

![Hücre haritası](figures/ext_cell_map.png)

## 3. Seyirci sayısı: doz-etki (E4)

Kaynak: İngilizce Wikipedia kulüp sezon sayfaları (`src/collect_attendance.py`, ham tablo `data/external/attendance_wikipedia_2021_2025.csv`). Her eşleşmede Wikipedia skoru TFF skoruyla karşılaştırıldı; uyuşmayan yok. Seyirci sayısı bilinen seyircili maçlar:

| Stadyum | Maç | En az | Medyan | En çok |
|---|---|---|---|---|
| Beşiktaş (BJK) | 17 | 20.161 | 32.966 | 39.558 |
| Kadıköy (FB) | 44 | 8.637 | 38.123 | 45.798 |
| Seyrantepe (GS) | 43 | 10.616 | 43.496 | 54.119 |
| Başakşehir (IBFK) | 24 | 221 | 1.774 | 7.771 |
| Kasımpaşa (KAS) | 20 | 727 | 1.998 | 7.454 |

Beşiktaş ve Kasımpaşa'da birçok maçın seyircisi Wikipedia'da yok; bu maçlar E4'e girmedi. Eksiklik seyirciyle ilişkili olabilir (küçük maçlar daha az yazılıyor), bu bir sınırlılık.

| Model | Maç öncesi | Maç sırası | Maç sonrası |
|---|---|---|---|
| Stadyum içi (asıl test) | -1,66 [-3,31; -0,02], p 0,0469 | -2,19 [-3,43; -0,95], p 0,0005 | -5,68 [-7,98; -3,38], p <0,0001 |
| Stadyumlar arası dahil | -2,61 [-3,41; -1,82], p <0,0001 | -2,10 [-2,77; -1,42], p <0,0001 | -6,79 [-7,41; -6,17], p <0,0001 |

Sayılar: her 10.000 ek seyirci için etkideki değişim (yüzde puan; negatif = daha fazla yavaşlama).

| Seyirci bandı | Maç | Maç öncesi | Maç sırası | Maç sonrası |
|---|---|---|---|---|
| <10 bin | 46 | -2,6 [-4,0; -1,2] | -1,8 [-3,3; -0,2] | -1,4 [-3,0; 0,3] |
| 10-30 bin | 19 | -9,3 [-12,4; -6,0] | -2,9 [-5,2; -0,6] | -14,0 [-18,3; -9,4] |
| 30 bin+ | 83 | -11,9 [-13,8; -9,8] | -8,8 [-10,5; -7,2] | -23,8 [-25,3; -22,3] |

![Seyirci bantları](figures/ext_attendance_bands.png)

![Seyirci ve maç sonrası etki](figures/ext_attendance_scatter.png)

- 'Stadyum içi' model en önemli satır: büyük stadyum = büyük etki farkını dışarıda bırakıp yalnızca aynı stadyumun kalabalık ve tenha maçlarını karşılaştırıyor. Eğim yine negatif ve anlamlı.
- Doz-etki ilişkisi nedensellik için güçlü bir işaret (Bradford Hill ölçütlerinden 'biyolojik gradyan'). Yine de seyirci sayısı rastgele değil: önemli maçlar hem kalabalık hem farklı olabilir.

## 4. Maç sonucu ve derbi (E1)

Maç sayıları (ana örneklem, 276 maç): ev sahibi kazandı 172, berabere 49, kaybetti 55; derbi 18; seyircili 217.

**Ham (her sonuç grubu için ayrı M1, yalnız seyircili maçlar):**

| Grup | Maç | Maç öncesi | Maç sırası | Maç sonrası |
|---|---|---|---|---|
| Ev sahibi kazandı | 141 | -7,3 [-8,9; -5,7] | -5,0 [-6,4; -3,6] | -14,2 [-16,2; -12,0] |
| Berabere | 35 | -4,8 [-7,5; -2,0] | -3,5 [-5,6; -1,4] | -11,8 [-15,7; -7,6] |
| Ev sahibi kaybetti | 41 | -2,5 [-5,3; 0,4] | -2,0 [-4,3; 0,4] | -8,8 [-12,0; -5,6] |

**Düzeltilmiş (etkileşim modeli; referans: berabere, derbi değil, hafta içi, FB):** yüzde puan farkı, BH-FDR q değeri (sonuç ve derbi terimleri üzerinde).

| Model | Terim | Maç öncesi | Maç sırası | Maç sonrası |
|---|---|---|---|---|
| Tüm maçlar | Kazandı | 0,1 (q=0,997) | 1,5 (q=0,587) | 1,9 (q=0,587) |
| Tüm maçlar | Kaybetti | 0,8 (q=0,801) | 1,6 (q=0,587) | 1,2 (q=0,801) |
| Tüm maçlar | Derbi | 1,2 (q=0,938) | 0,0 (q=0,997) | -6,3 (q=0,209) |
| Seyircili maçlar | Kazandı | -0,6 (q=0,810) | 0,4 (q=0,810) | 1,4 (q=0,810) |
| Seyircili maçlar | Kaybetti | 0,7 (q=0,810) | 0,5 (q=0,810) | 0,7 (q=0,810) |
| Seyircili maçlar | Derbi | 2,2 (q=0,810) | 0,6 (q=0,810) | -7,6 (q=0,021) |

![Sonuç ve derbi](figures/ext_result_derby.png)

- **Doğal yanlışlama testi:** Sonuç maç bitmeden bilinmez; bu yüzden 'maç öncesi' sütununda sonuç etkisi sıfır olmalı. Öyle çıktı. Model gelecekten bilgi sızdırmıyor.
- Ham tabloda kazanılan maçlarda düşüş daha büyük görünüyor; ama düzeltilmiş modelde fark kayboluyor. Sebep: FB ve GS evde daha çok kazanıyor ve zaten en büyük etkiler bu stadyumlarda. Sunumda 'korelasyon ≠ nedensellik' örneği olarak kullanılabilir.

## 5. Permütasyon testi (E3)

Her maçın günleri (maç günü + kontrol günleri, medyan 5 gün) arasında 'maç günü' etiketi rastgele verildi ve M1 yeniden tahmin edildi (2000 kez).

| Pencere | Gerçek etki (%) | Permütasyon %95 aralığı (%) | p (tek yönlü) | Holm p |
|---|---|---|---|---|
| Maç öncesi (−3..−1) | -4,95 | [-1,03; 1,03] | 0,0005 | 0,0015 |
| Maç sırası (0..+1) | -3,38 | [-0,91; 0,89] | 0,0005 | 0,0015 |
| Maç sonrası (+2..+3) | -10,52 | [-1,16; 1,22] | 0,0005 | 0,0015 |

![Permütasyon](figures/ext_permutation.png)

- p değeri 1/(permütasyon+1)'den küçük olamaz; tablodaki değer 'hiçbir permütasyon gerçek kadar uç değil' demek.
- Bu test, kontrol günlerinin birden çok maçta tekrar kullanılması ve kümelenmiş SE'nin küçük örneklem varsayımları gibi endişelerden bağımsızdır.

## 6. Sınırlılıklar

- Hepsi keşifsel; H1 tek birincil hipotez. Çoklu test için ilgili tablolarda BH-FDR verildi.
- Mesafe hücre merkezinden ölçülüyor (hücre ≈ 0,9 × 0,6 km); 1 km altı çözünürlük yok.
- Seyirci verisi Wikipedia'dan; BJK ve KAS'ta eksik. Skor kontrolü eşleşmenin doğru olduğunu gösteriyor, sayıların kendisi kaynağa bağlı.
- Maç sonucu sonradan bilinen bir şey; 'maç sonrası' farkı sonucun kendisinden değil, sonuçla birlikte değişen başka şeylerden (kutlama, erken çıkış) de gelebilir.

## 7. Yeniden üretim

```powershell
.\.venv\Scripts\python.exe src/collect_attendance.py
.\.venv\Scripts\python.exe src/model_extensions.py
```
