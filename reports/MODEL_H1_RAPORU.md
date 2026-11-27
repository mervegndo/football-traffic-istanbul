# H1 regresyon modeli: maç günü hız etkisi (final aşaması taslağı)

Bu dosya `python src/model_h1.py` ile otomatik üretilir. Sayılar her çalıştırmada CSV'lerden yeniden yazılır; yorum cümleleri sayılara bakılarak yazıldı, veri değişirse kontrol edin. Kodun sade anlatımı: [docs/KOD_ACIKLAMA_model_h1.md](../docs/KOD_ACIKLAMA_model_h1.md).

## 1. Kısa özet

- **H1 desteklendi.** Hava, Ramazan/iftar, okul tatili ve tatil etkileri düzeltildikten sonra da maç günü halka 0-1 hızları kontrol günlerinden düşük: maç öncesi -4,9 %, maç sırası -3,4 %, maç sonrası -10,5 % (276 maç; Holm sonrası 3/3 pencere p<0,05).
- Kontrol değişkenleri etkiyi neredeyse hiç değiştirmiyor (M0 ile M1 arasındaki fark ≤ 0,11 puan). Yani Faz 1'deki eşleştirme (aynı hafta günü, aynı saat, ±1-4 hafta) zaten bu etkenleri büyük ölçüde dengelemiş.
- Yanlışlama testleri temiz: ±24 saat placebo ve deplasman testinde 9 karşılaştırmanın 2 tanesi Holm sonrası anlamlı. Etkiler sıfıra yakın ve hepsi ±1,5 %'in içinde.
- Etki stadyuma göre çok farklı: Kadıköy ve Seyrantepe'de büyük, Beşiktaş'ta maç sonrası belirgin, Başakşehir (otoyol hücreleri) ve Kasımpaşa'da küçük ya da yok.
- Dikkat: olay çalışmasında başlamadan 4-6 saat önce de hız düşük (−6, −5, −4 saatleri birlikte sıfır: Wald p = <0,0001). Bu düşüş en çok Kadıköy ve Seyrantepe'de, Başakşehir ve Kasımpaşa'da yok. Erken gelen taraftar hareketliliğiyle uyumlu, ama ayrıca kanıtlanmış değil (bölüm 6).

## 2. Veri ve örneklem

- Birim: (maç, gün, hücre, göreli saat). Her maç için maç günü ve o maçın kontrol günleri aynı tabloda. Ana model tablosu 82.389 satır ve 14.543 sabit etki grubu (maç × hücre × göreli saat) içeriyor.
- H1 örneklemi Faz 1 ile aynı kuraldan geliyor (283 maç). Yeni olarak aynı stadyumda Avrupa/kupa/milli/hazırlık maçı ya da başka bir takımın lig maçı olan **44 kontrol günü** çıkarıldı. Bu yüzden 7 maçın hiçbir hücre-saatinde 3 kontrol değeri kalmadı ve ana model 276 maçla kuruldu. Etkinlikli günleri tutan sürüm sağlamlık tablosunda.
- Eşleştirme kuralı Faz 1 ile aynı: bir hücre-saat, maç günü değeri ve en az 3 kontrol günü değeri varsa kullanılır.
- Yeni değişkenler: okul tatili ve Ramazan/iftar (`collect_calendar_faz2.py`, MEB ve Diyanet tarihleri), etkinlikler (`collect_events.py`, Wikipedia; 159 stadyum etkinliği ve 5 İstanbul Maratonu).

## 3. Model

```
log(hız)  =  b_pre·MAÇ_pre + b_during·MAÇ_during + b_post·MAÇ_post
           + g1·yağış + g2·sıcaklık + g3·rüzgâr + g4·kar + g5·tatil + g6·okul tatili
           + g7·Ramazan + g8·iftar öncesi saat + g9·iftar saati + g10·şehir etkinliği
           + a[maç × hücre × göreli saat]  +  hata
```

- `MAÇ_w` = 1 ise satır maç gününe ve o pencereye ait, kontrol günlerinde 0.
- `a[...]` sabit etkisi: her grup kendi ortalamasıyla karşılaştırılır. Böylece maç günü yalnızca aynı maçın, aynı hücrenin, aynı saatteki kontrol günleriyle kıyaslanır. Stadyum, sezon, hafta günü, başlama saati, hücrenin otoyol olması gibi maç boyunca sabit her şey bu terimin içinde kalır.
- `b_w` log farkıdır; yüzdeye çevirmek için 100·(e^b − 1).
- Her maç her pencerede eşit ağırlık alır (KARARLAR: analiz birimi maç). Standart hatalar maça göre kümelenir.
- H1 ailesi üç pencere, tek yönlü test (hız düşer), Holm düzeltmesi.
- Karma (mixed) model kullanılmadı: sadece 5 stadyum var, 5 gruptan rastgele etki varyansı güvenilir tahmin edilemez. Sabit etki aynı soruyu daha az varsayımla cevaplıyor.

## 4. Ana sonuçlar (H1)

| Pencere | n maç | M1 etki | %95 GA | M1 km/s | Holm p (tek yönlü) | M0 etki | Faz 1 medyan / ortalama |
|---|---|---|---|---|---|---|---|
| Maç öncesi (−3..−1) | 276 | -4,95 % | [-6,04; -3,85] | -1,32 km/s | <0,0001 | -4,84 % | -3,01 % / -4,43 % |
| Maç sırası (0..+1) | 276 | -3,38 % | [-4,35; -2,40] | -1,25 km/s | <0,0001 | -3,29 % | -2,33 % / -3,57 % |
| Maç sonrası (+2..+3) | 276 | -10,52 % | [-11,99; -9,03] | -3,64 km/s | <0,0001 | -10,45 % | -6,58 % / -10,09 % |

Faz 1 sütunu, aynı maçların `match_effects.csv` farklarının medyanı ve ortalamasıdır. Regresyon katsayısı bir ortalamadır; Faz 1'in ana ölçüsü ise medyandı. Büyük stadyumlardaki güçlü düşüşler ortalamayı medyandan daha negatif yapar, bu yüzden iki sayı birebir aynı olmak zorunda değil. Yön ve büyüklük sırası (maç sonrası > maç öncesi > maç sırası) aynı.

## 5. Kontrol değişkenleri

Katsayılar yaklaşık yüzde etkidir (100·b). Bunlar ana sorunun cevabı değil, modelin mantıklı davranıp davranmadığını gösteren kontrollerdir.

| Değişken | Etki (%, yaklaşık) | %95 GA | p (iki yönlü) |
|---|---|---|---|
| Yağış (mm/saat) | -1,30 | [-2,15; -0,45] | 0,0028 |
| Sıcaklık (°C) | -0,13 | [-0,22; -0,04] | 0,0057 |
| Rüzgâr (km/s) | -0,00 | [-0,05; 0,04] | 0,8685 |
| Kar yağışı var (0/1) | 3,01 | [-4,03; 10,05] | 0,4027 |
| Resmi tatil / arife (0/1) | -1,27 | [-8,26; 5,72] | 0,7218 |
| Okul tatili (0/1) | 0,19 | [-0,72; 1,09] | 0,6863 |
| Ramazan günü (0/1) | 4,17 | [2,71; 5,63] | <0,0001 |
| Ramazan, iftardan önceki saat (0/1) | 0,32 | [-1,63; 2,27] | 0,7514 |
| Ramazan, iftar saati (0/1) | 7,57 | [5,64; 9,50] | <0,0001 |
| Şehir geneli etkinlik saati (0/1) | -10,58 | [-22,03; 0,88] | 0,0704 |


- İftar saatinde yollar belirgin şekilde hızlanıyor (7,6 %) ve Ramazan günleri genel olarak biraz daha hızlı (4,2 %). Bu beklenen bir sonuç ve değişkenin doğru kodlandığını gösteriyor.
- Yağışın her mm'si hızı yaklaşık -1,3 % düşürüyor.
- Okul tatili katsayısı küçük ve belirsiz. Kontrol günleri ±1-4 hafta içinden seçildiği için maç ve kontrol günlerinin çoğu aynı okul dönemine düşüyor, yani bu değişkenin değiştiği satır az.

## 6. Olay çalışması (saat saat etki)

![Olay çalışması](figures/model_event_study.png)

| rel_hour | Etki (%) | %95 GA |
|---|---|---|
| -6 | -1,06 | [-1,76; -0,35] |
| -5 | -2,10 | [-2,92; -1,28] |
| -4 | -3,61 | [-4,68; -2,52] |
| -3 | -3,75 | [-4,87; -2,62] |
| -2 | -4,50 | [-5,71; -3,28] |
| -1 | -6,11 | [-7,42; -4,79] |
| 0 | -3,35 | [-4,52; -2,16] |
| 1 | -3,10 | [-4,02; -2,16] |
| 2 | -12,81 | [-14,49; -11,09] |
| 3 | -7,43 | [-9,06; -5,77] |
| 4 | -2,16 | [-3,28; -1,01] |
| 5 | -0,40 | [-1,34; 0,54] |
| 6 | 0,17 | [-0,58; 0,94] |

- Etki +4'ten sonra kayboluyor (+5 ve +6 saatleri sıfırdan ayırt edilemiyor). Kontrol günleri maç gecesinin geç saatlerinde maç gününe benziyor; bu, karşılaştırmanın sistematik olarak kaymadığını destekliyor.
- −6, −5, −4 saatlerinde de düşüş var (-1,1, -2,1, -3,6 %). Stadyumlara bakınca (aşağıdaki şekil ve bölüm 7'deki son sütun) bu düşüş en çok Kadıköy'de, sonra Seyrantepe ve Beşiktaş'ta; Başakşehir ve Kasımpaşa'da yok. Kalabalığı en büyük stadyumlarda taraftarın saatler önce gelmesiyle (kortej, stat çevresinde toplanma) uyumlu. Eğer sorun kontrol günlerinin kötü seçilmesi olsaydı tüm stadyumlarda görülmesi beklenirdi. Yine de bunu doğrudan test etmedik; raporda "öncü etki" olarak dürüstçe yazılmalı. KARARLAR'daki açık nokta (FB 22.10.2023'te düşüşün −4'te başlaması) tüm maçlarda da görülüyor.

![Olay çalışması, stadyumlara göre](figures/model_event_study_stadium.png)

## 7. Etki hangi koşulda büyük? (M2, keşifsel)

### Stadyumlara göre

| Stadyum | n maç | Maç öncesi (−3..−1) | Maç sırası (0..+1) | Maç sonrası (+2..+3) | −6..−4 ort. (%) |
|---|---|---|---|---|---|
| Kadıköy (FB) | 55 | -11,9 [-14,1; -9,6] | -4,4 [-5,9; -2,8] | -14,8 [-17,2; -12,3] | -6,2 |
| Beşiktaş (BJK) | 53 | -2,5 [-4,5; -0,5] | -2,5 [-4,9; -0,0] | -14,4 [-16,9; -11,8] | -1,9 |
| Seyrantepe (GS) | 57 | -8,1 [-11,1; -5,0] | -8,1 [-10,5; -5,7] | -20,4 [-23,6; -17,0] | -3,3 |
| Başakşehir (IBFK) | 58 | -0,1 [-0,9; 0,7] | -0,1 [-1,4; 1,2] | -0,2 [-1,6; 1,2] | 0,9 |
| Kasımpaşa (KAS) | 53 | -1,8 [-3,4; -0,2] | -1,8 [-3,9; 0,4] | -1,3 [-3,2; 0,6] | -0,7 |

![Stadyum ve deplasman](figures/model_stadium.png)

### Etkileşim modeli

Referans maç: Kadıköy (FB), 19:00-19:59 başlama, hafta içi, derbi değil, seyircili. Referans maçın etkisi: öncesi -13,2 %, sırası -4,6 %, sonrası -14,2 %. Tablodaki sayılar bu referansa göre yüzde PUAN farkıdır (pozitif = düşüş daha küçük). q: 27 etkileşim testinin tamamı üzerinde BH-FDR. * = q<0,05.

| Özellik | Maç öncesi (−3..−1) | Maç sırası (0..+1) | Maç sonrası (+2..+3) |
|---|---|---|---|
| Başlama 13-17 | -0,1 (q=0,931) | -2,4 (q=0,175) | -2,7 (q=0,220) |
| Başlama 20+ | 1,1 (q=0,542) | -1,9 (q=0,199) | -1,2 (q=0,553) |
| Hafta sonu | -0,9 (q=0,542) | 0,8 (q=0,542) | -3,0 (q=0,060) |
| Derbi | 1,2 (q=0,798) | -0,2 (q=0,931) | -6,7 (q=0,027) * |
| Seyircisiz (2020-21) | 6,6 (q=0,000) * | 3,9 (q=0,006) * | 11,5 (q=0,000) * |
| Stadyum BJK | 10,0 (q=0,000) * | 1,9 (q=0,270) | 0,3 (q=0,902) |
| Stadyum GS | 4,0 (q=0,061) | -3,8 (q=0,019) * | -6,9 (q=0,001) * |
| Stadyum IBFK | 12,8 (q=0,000) * | 4,6 (q=0,000) * | 15,4 (q=0,000) * |
| Stadyum KAS | 11,1 (q=0,000) * | 3,2 (q=0,027) * | 14,6 (q=0,000) * |

- Stadyum farkları en güçlü açıklayıcı. Diğer her şey sabitken Başakşehir ve Kasımpaşa'da düşüş referanstan çok daha küçük, Seyrantepe'de maç sırası ve sonrası daha büyük.
- Seyircisiz 2020-21 sezonunda düşüş belirgin şekilde daha küçük. Bu sezon pandemi kısıtlamalarıyla iç içe olduğu için nedensel yorum yapılmaz (KARARLAR); "seyirci yokken etki zayıflıyor" ile tutarlı bir betimlemedir.
- Başlama saati bandı, stadyum ve diğer değişkenler sabit tutulunca anlamlı değil (Faz 1 keşifsel bulgusuyla aynı).
- Maç sonrası penceresinde hafta sonu maçlarında düşüş 3,0 puan daha büyük (q=0,060). Derbilerde de daha büyük (6,7 puan) ama q=0,027, yani 0,05 sınırının hemen üstünde: "olası" diye yazılmalı.

## 8. Sağlamlık ve yanlışlama testleri

![Sağlamlık](figures/model_robustness.png)

| Senaryo | n maç | Maç öncesi (−3..−1) | Maç sırası (0..+1) | Maç sonrası (+2..+3) | Holm p (pre, during, post) |
|---|---|---|---|---|---|
| M0: kontrol değişkeni yok | 276 | -4,84 [-5,94; -3,72] | -3,29 [-4,27; -2,30] | -10,45 [-11,93; -8,95] | <0,0001, <0,0001, <0,0001 |
| M1: ana model | 276 | -4,95 [-6,04; -3,85] | -3,38 [-4,35; -2,40] | -10,52 [-11,99; -9,03] | <0,0001, <0,0001, <0,0001 |
| Ağırlıksız (hücre-saat eşit) | 276 | -5,49 [-6,63; -4,34] | -3,64 [-4,62; -2,64] | -10,56 [-12,06; -9,04] | <0,0001, <0,0001, <0,0001 |
| SE aya göre kümelenmiş | 276 | -4,95 [-6,23; -3,65] | -3,38 [-4,45; -2,30] | -10,52 [-12,54; -8,45] | <0,0001, <0,0001, <0,0001 |
| 2020-21 sezonu hariç | 217 | -6,14 [-7,40; -4,86] | -4,20 [-5,30; -3,08] | -12,83 [-14,48; -11,14] | <0,0001, <0,0001, <0,0001 |
| Etkinlikli kontrol günleri dahil | 283 | -4,94 [-6,00; -3,87] | -3,37 [-4,33; -2,41] | -10,48 [-11,92; -9,01] | <0,0001, <0,0001, <0,0001 |
| Ortak gün maçları dahil | 286 | -4,81 [-5,88; -3,73] | -3,29 [-4,24; -2,32] | -10,37 [-11,81; -8,92] | <0,0001, <0,0001, <0,0001 |
| Kontrol ±1-2 hafta | 112 | -4,06 [-5,78; -2,30] | -4,12 [-5,79; -2,43] | -10,11 [-12,57; -7,57] | <0,0001, <0,0001, <0,0001 |
| Halka 2 (dış halka) | 276 | -2,44 [-3,23; -1,65] | -0,67 [-1,44; 0,10] | -3,69 [-4,61; -2,77] | <0,0001, 0,0440, <0,0001 |
| Placebo −24 saat | 137 | -0,99 [-2,01; 0,05] | -0,54 [-1,61; 0,55] | -0,80 [-1,55; -0,04] | 0,1220, 0,3292, 0,1156 |
| Placebo +24 saat | 144 | -1,63 [-2,90; -0,35] | -1,42 [-2,58; -0,24] | -0,59 [-1,71; 0,54] | 0,0387, 0,0387, 0,3048 |
| Deplasman testi | 251 | -0,92 [-1,76; -0,07] | 0,35 [-0,54; 1,24] | -0,48 [-1,29; 0,34] | 0,1040, 0,4968, 0,4968 |

- Ana sonuç bütün sağlamlık senaryolarında aynı yönde ve benzer büyüklükte. En büyük değişiklik 2020-21 hariç tutulunca (etki büyüyor, çünkü seyircisiz sezon etkiyi zayıflatıyordu) ve ±2 hafta kontrolde (örneklem küçülüyor, aralıklar genişliyor).
- Halka 2'de (stadyumdan daha uzak hücreler) etki yaklaşık yarıya iniyor: etki stadyuma yaklaştıkça artıyor.
- Placebo: maçlar bir gün kaydırıldığında (Emre'nin Faz 1 kurallarıyla aynı seçim) etki sıfıra yakın. Testler iki yönlü, Holm ile.
- Deplasman testi (Faz 1'de yapılmamıştı): 5 takım deplasmandayken, maç saatinde kendi stadyumlarının hücrelerinde aynı model. Stadyumun kendisinde (veya ortak hücreli komşusunda) o gün maç ya da etkinlik varsa gün kullanılmadı. Etki sıfıra yakın: hız düşüşü takımın kendisinden değil, stadyumdaki maçtan geliyor.

Deplasman testi, stadyumlara göre:

| Stadyum | n deplasman | Maç öncesi (−3..−1) | Maç sırası (0..+1) | Maç sonrası (+2..+3) |
|---|---|---|---|---|
| Kadıköy (FB) | 53 | -0,7 [-2,1; 0,8] | 1,3 [0,1; 2,5] | 0,2 [-0,8; 1,2] |
| Beşiktaş (BJK) | 45 | -2,9 [-5,0; -0,6] | -0,5 [-3,1; 2,1] | -0,6 [-2,6; 1,5] |
| Seyrantepe (GS) | 48 | -2,8 [-5,0; -0,5] | 0,6 [-1,9; 3,3] | -1,1 [-3,3; 1,1] |
| Başakşehir (IBFK) | 56 | 0,7 [-0,3; 1,7] | 0,9 [-0,1; 1,8] | 0,9 [-0,1; 2,0] |
| Kasımpaşa (KAS) | 49 | 0,6 [-1,4; 2,8] | -0,8 [-3,0; 1,5] | -2,1 [-4,4; 0,3] |

## 9. Sınırlılıklar

- Gözlemsel çalışma: maç günleri rastgele atanmadı. Sabit etkiler ve kontroller bilinen farkları düzeltir, bilinmeyenleri düzeltemez.
- Kontrol günleri birden fazla maçta tekrar kullanılabiliyor. Maça göre kümelenmiş SE bunu tamamen yakalamaz; aya göre kümelenmiş sürüm daha geniş aralık veriyor ama sonuç değişmiyor.
- Hava verisi stadyum noktası için tek değer (Open-Meteo, 9-25 km çözünürlük).
- Etkinlik listesi Wikipedia'dan; konserler ve diğer büyük etkinlikler yok. İstanbul Maratonu saatleri yaklaşık.
- Okul tatili tarihleri ulusal MEB takvimi; 2020-21 yılının çoğu uzaktan eğitimdi.
- İftar saati gün batımı formülünden (+7 dk temkin), Diyanet vaktinden birkaç dakika sapabilir; saat kutusu kullanıldığı için önemsiz.

## 10. Yeniden üretim

```powershell
.\.venv\Scripts\python.exe src/collect_calendar_faz2.py
.\.venv\Scripts\python.exe src/collect_events.py
.\.venv\Scripts\python.exe src/model_h1.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Sürümler ve girdi SHA-256 değerleri: `data/processed/model_h1_manifest.json`. Python 3.13.14, pandas 3.1.1, statsmodels 0.15.0.
