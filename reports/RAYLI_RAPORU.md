# Raylı sistem eki: maç günü stadyuma yakın istasyonlarda yolcu artışı

`src/model_rail.py` tarafından üretildi. Veri: İBB Açık Veri, "Raylı Sistemler İstasyon Bazlı Yolcu ve Yolculuk Sayıları" (günlük, istasyon bazında; `collect_rail.py`, anlık görüntü `data/external/rail_istasyon_gunluk_2021_2025.csv`). Sayılar istasyona GİRİŞ (kart basma); çıkışlar sayılmıyor.

## Yöntem

- Seyircili 195 iç saha maçı (Ağustos 2021 - Ocak 2025; raylı sistem verisi 2021'de başlıyor).
- Maç günü değeri: stadyuma yakın istasyon grubuna o gün giren yolcu. Kontrol: Faz 1 kontrol günleri (aynı haftanın günü, +-1-4 hafta). O stadyumda başka maç/etkinlik olan günler, İBB UYM duyurularından bulunan başka futbol günleri ve maraton günleri kontrol olamaz. En az 3 kontrol günü, medyan.
- Olay çalışması: aynı hesap maçtan 3 gün önce ile 3 gün sonra arası (kontrol günleri de aynı kadar kaydırılır). Etki gerçekse yalnız maç gününde görünmeli.
- Test: log(maç günü / kontrol) için Wilcoxon işaretli sıra testi (iki yönlü), 5 ana grup için Holm. Ortalama fark için bootstrap %95 güven aralığı (2.000 tekrar).
- Komşu günlere göre test (asıl karar bu): her maçta maç günü log oranından bir gün önce ve bir gün sonranın log oranlarının ortalaması çıkarılır. Komşu günlerde de küçük bir kayma olursa (ör. kontrol medyanı sadece 3-4 günden hesaplandığı için) bu fark onu temizler. Aynı Wilcoxon + Holm.

## İstasyonlar

| Stadyum | Grup | İstasyon | Uzaklık (km) | Ana grup | Gün sayısı | Günlük ort. giriş |
|---|---|---|---|---|---|---|
| GS | GS_seyrantepe | Seyrantepe 1 Batı (M2) | 0,45 | evet | 1826 | 2.817 |
| GS | GS_seyrantepe | Seyrantepe 2 Doğu (M2) | 0,45 | evet | 1782 | 1.601 |
| GS | GS_seyrantepe | Seyrantepe 3 Stad Girişi (M2) | 0,45 | evet | 1826 | 5.812 |
| GS | GS_sanayi | Sanayi Mah. Güney (M2) | 1,54 | hayır | 1826 | 5.305 |
| GS | GS_sanayi | Sanayi Mah. Kuzey (M2) | 1,54 | hayır | 1777 | 5.040 |
| FB | FB_sogutlucesme | Söğütlüçeşme (Marmaray) | 0,56 | evet | 1825 | 13.520 |
| FB | FB_sogutlucesme | Söğütlüçeşme (Marmaray) | 0,56 | evet | 1824 | 14.320 |
| FB | FB_kadikoy | Kadıköy Doğu (M4) | 1,22 | hayır | 1826 | 26.001 |
| FB | FB_kadikoy | Kadıköy Batı (M4) | 1,31 | hayır | 1826 | 8.327 |
| FB | FB_ayrilikcesme | Ayrılıkçeşme (M4) | 1,46 | hayır | 1826 | 27.609 |
| FB | FB_ayrilikcesme | Ayrılıkçeşmesi (Marmaray) | 1,56 | hayır | 1826 | 35.728 |
| BJK | BJK_kabatas | Kabataş (T1) | 0,55 | evet | 1747 | 3.117 |
| BJK | BJK_kabatas | Kabataş 2 (T1) | 0,60 | evet | 1824 | 13.049 |
| BJK | BJK_kabatas | Kabataş (F1 füniküler) | 0,60 | evet | 1753 | 8.888 |
| BJK | BJK_taksim | Taksim (F1 füniküler) | 0,70 | hayır | 1782 | 6.486 |
| BJK | BJK_taksim | Taksim Güney (M2) | 0,74 | hayır | 1822 | 37.812 |
| BJK | BJK_macka | Maçka (TF1 teleferik) | 0,62 | hayır | 1756 | 1.098 |
| KAS | KAS_sishane | Şişhane Güney (M2) | 0,49 | evet | 1826 | 11.297 |
| KAS | KAS_sishane | Şişhane Kuzey (M2) | 0,49 | evet | 1784 | 12.990 |
| KAS | KAS_sishane | Beyoğlu (Tünel) | 0,50 | evet | 1803 | 3.234 |
| IBFK | IBFK_m3 | Metrokent (M3) | 1,78 | evet | 1826 | 6.186 |
| IBFK | IBFK_m3 | Onurkent (M3) | 1,79 | evet | 1070 | 2.123 |

## Sonuç 1: maç günü yolcu artışı

| İstasyon grubu | Maç | Kontrol günü ort. | Fazladan giriş (ort.) [%95 GA] | Artış (medyan) [%95 GA] | Maç günü daha yüksek | Holm p | Komşu günlere göre artış (medyan) [%95 GA] | Komşu günlere göre p |
|---|---|---|---|---|---|---|---|---|
| GS: Seyrantepe (M2, 3 istasyon) (ana) | 46 | 9.180 | 16.555 [14.428; 19.097] | %160,0 [138,7; 209,5] | %100 | < 0,0001 | %169,2 [132,0; 238,4] | < 0,0001 |
| FB: Söğütlüçeşme (Marmaray) (ana) | 43 | 27.109 | 9.957 [7.847; 12.665] | %32,4 [25,4; 42,8] | %100 | < 0,0001 | %31,2 [24,5; 35,0] | < 0,0001 |
| BJK: Kabataş (T1 + F1) (ana) | 39 | 24.291 | 6.126 [4.722; 7.511] | %23,9 [17,7; 32,1] | %87 | < 0,0001 | %25,4 [17,4; 29,6] | < 0,0001 |
| KAS: Şişhane + Tünel (ana) | 44 | 28.048 | 1.806 [869; 2.942] | %4,1 [1,4; 7,7] | %77 | 0,0003 | %2,6 [-0,8; 4,2] | 0,147 |
| IBFK: Metrokent + Onurkent (M3) (ana) | 21 | 7.456 | 443 [125; 767] | %5,5 [3,1; 8,7] | %76 | 0,022 | %5,8 [3,0; 11,2] | < 0,0001 |
| GS: Sanayi Mah. (M2) | 46 | 9.791 | 977 [500; 1.538] | %7,0 [4,9; 10,6] | %83 | - | %6,7 [5,0; 12,5] | < 0,0001 (düzeltmesiz) |
| FB: Ayrılıkçeşme (M4 + Marmaray) | 43 | 59.278 | 5.112 [1.773; 9.569] | %3,6 [0,2; 7,2] | %67 | - | %2,0 [1,0; 3,4] | 0,018 (düzeltmesiz) |
| FB: Kadıköy (M4) | 43 | 36.414 | 5.032 [2.675; 7.750] | %8,1 [3,5; 19,0] | %72 | - | %4,8 [2,7; 11,0] | 0,0011 (düzeltmesiz) |
| BJK: Maçka (teleferik) | 41 | 1.137 | 133 [30; 241] | %13,2 [2,5; 22,0] | %71 | - | %19,3 [8,9; 25,5] | 0,0057 (düzeltmesiz) |
| BJK: Taksim (M2 + F1) | 41 | 44.736 | 3.090 [1.482; 4.716] | %7,1 [2,8; 13,7] | %76 | - | %8,0 [5,0; 9,7] | < 0,0001 (düzeltmesiz) |

Ana gruplarda p değerleri Holm düzeltmeli (5 grup). İkincil gruplar (daha uzak istasyonlar) sadece bilgi için, düzeltmesiz.
IBFK: Metrokent + Onurkent (M3): grubun bütün istasyonlarının verisi 05.10.2022 tarihinde başlıyor; bu gruba sadece o tarihten sonraki maçlar giriyor.

## Sonuç 2: olay çalışması (ana gruplar, medyan artış %)

| İstasyon grubu | -3 | -2 | -1 | 0 (maç) | +1 | +2 | +3 |
|---|---|---|---|---|---|---|---|
| GS: Seyrantepe (M2, 3 istasyon) | 1,8 | 1,7 | 1,4 | 160,0 | 2,2 | 0,4 | 1,5 |
| FB: Söğütlüçeşme (Marmaray) | 1,9 | 2,7 | 3,1 | 32,4 | 2,1 | 0,5 | 0,1 |
| BJK: Kabataş (T1 + F1) | 0,4 | 2,5 | 1,9 | 23,9 | 0,2 | -1,6 | 1,3 |
| KAS: Şişhane + Tünel | 2,1 | 3,1 | 3,5 | 4,1 | 2,7 | 2,2 | 1,9 |
| IBFK: Metrokent + Onurkent (M3) | -1,5 | 0,0 | 1,2 | 5,5 | 0,1 | -1,7 | -2,0 |

![Olay çalışması](figures/rayli_olay_calismasi.png)

## Sonuç 3: seyircinin ne kadarı raylı sistemle dönüyor? (kaba oran)

| Stadyum | Maç | Seyirci (medyan) | Fazladan giriş (medyan) | Fazladan giriş / seyirci (medyan) [çeyrekler] | Eğim: seyirci başına fazladan giriş [%95 GA] |
|---|---|---|---|---|---|
| GS | 43 | 43.496 | 15.629 | %38 [%34; %41] | 0,35 [0,14; 0,55] |
| FB | 43 | 38.216 | 8.029 | %25 [%17; %34] | 0,35 [0,20; 0,49] |
| BJK | 13 | 32.923 | 8.655 | %26 [%23; %30] | 0,27 [-0,05; 0,59] |
| KAS * | 19 | 2.042 | 1.125 | %50 [%5; %175] | 0,15 [-0,48; 0,78] |
| IBFK | 5 | 3.815 | 387 | %20 [%-10; %31] | - [-; -] |

Oran kaba: (1) sadece girişler sayılıyor, yani bu sayı aslında maçtan sonra stadyumun yanındaki istasyondan binenler; maça raylı sistemle gelip başka yolla dönen seyirci görünmüyor. (2) Aynı gün istasyona gelen ama maça gitmeyen yolcular da farkın içinde. (3) Seyirci sayısı Wikipedia'dan, her maç için yok.

\* Bu stadyumda maç günü artışı komşu günlerden ayrışmıyor (Sonuç 1); oran gürültü, yorumlanmamalı.

## Yol ve ray yan yana

| Stadyum | Raylı sistem: fazladan giriş (ort.) | Artış (medyan) | Seyirciye oranı | Yol: maç sonrası hız etkisi (M1) |
|---|---|---|---|---|
| GS | 16.555 | %160,0 | %38 | %-20,4 [-23,6; -17,0] |
| FB | 9.957 | %32,4 | %25 | %-14,8 [-17,2; -12,3] |
| BJK | 6.126 | %23,9 | %26 | %-14,4 [-16,9; -11,8] |
| KAS * | 1.806 | %4,1 | - | %-1,3 [-3,2; 0,6] |
| IBFK | 443 | %5,5 | %20 | %-0,2 [-1,6; 1,2] |

\* Raylı sistemde maç günü artışı komşu günlerden ayrışmıyor.

## Sağlamlık

| Senaryo | İstasyon grubu | Maç | Fazladan giriş (ort.) | Artış (medyan) |
|---|---|---|---|---|
| Ana | GS: Seyrantepe (M2, 3 istasyon) | 46 | 16.555 | %160,0 |
| Konser günleri de çıkarıldı | GS: Seyrantepe (M2, 3 istasyon) | 44 | 15.875 | %151,7 |
| Kontrol ortalaması (medyan yerine) | GS: Seyrantepe (M2, 3 istasyon) | 46 | 16.303 | %148,7 |
| Sadece 2023 ve sonrası | GS: Seyrantepe (M2, 3 istasyon) | 31 | 15.353 | %151,7 |
| Ana | FB: Söğütlüçeşme (Marmaray) | 43 | 9.957 | %32,4 |
| Konser günleri de çıkarıldı | FB: Söğütlüçeşme (Marmaray) | 43 | 9.957 | %32,4 |
| Kontrol ortalaması (medyan yerine) | FB: Söğütlüçeşme (Marmaray) | 43 | 9.998 | %33,6 |
| Sadece 2023 ve sonrası | FB: Söğütlüçeşme (Marmaray) | 26 | 8.836 | %30,4 |
| Ana | BJK: Kabataş (T1 + F1) | 39 | 6.126 | %23,9 |
| Konser günleri de çıkarıldı | BJK: Kabataş (T1 + F1) | 36 | 6.370 | %24,6 |
| Kontrol ortalaması (medyan yerine) | BJK: Kabataş (T1 + F1) | 39 | 6.196 | %24,2 |
| Sadece 2023 ve sonrası | BJK: Kabataş (T1 + F1) | 23 | 6.248 | %32,1 |
| Ana | KAS: Şişhane + Tünel | 44 | 1.806 | %4,1 |
| Konser günleri de çıkarıldı | KAS: Şişhane + Tünel | 42 | 1.694 | %3,7 |
| Kontrol ortalaması (medyan yerine) | KAS: Şişhane + Tünel | 44 | 1.887 | %6,5 |
| Sadece 2023 ve sonrası | KAS: Şişhane + Tünel | 27 | 1.761 | %5,3 |
| Ana | IBFK: Metrokent + Onurkent (M3) | 21 | 443 | %5,5 |
| Konser günleri de çıkarıldı | IBFK: Metrokent + Onurkent (M3) | 21 | 443 | %5,5 |
| Kontrol ortalaması (medyan yerine) | IBFK: Metrokent + Onurkent (M3) | 21 | 600 | %8,2 |
| Sadece 2023 ve sonrası | IBFK: Metrokent + Onurkent (M3) | 21 | 443 | %5,5 |

## Yorum ve sınırlar

- Büyük üç stadyumda maç günü stadyuma en yakın istasyonlara giren yolcu belirgin biçimde artıyor (komşu günlere göre medyan artış: GS %169, FB %31, BJK %25); maçtan önceki ve sonraki günlerde böyle bir artış yok. Taraftar talebinin bir kısmı raylı sistemle karşılanıyor. Yine de yol hızları bu stadyumlarda maç sonrasında belirgin düşüyor (M1), yani raylı sistem talebin tamamını almıyor.
- Kasımpaşa: maç günündeki artış (%4,1) komşu günlerdeki kaymadan ayrışmıyor (komşu günlere göre %2,6, Holm p = 0,147). Yani maç etkisi görünmüyor; yol trafiğinde de etki yoktu. Seyirci az ve istasyon zaten çok kalabalık.
- Başakşehir: küçük ama komşu günlerden ayrışan bir artış var (ortalama 443 fazladan giriş, komşu günlere göre %5,8; Holm p < 0,0001). Seyirci az olduğu için beklenen büyüklükte; yol trafiğinde etki görülmemişti.
- Maçtan bir gün önce ve sonra da küçük bir pozitif kayma var (ana gruplarda %0,1 ile %3,5 arası). Bu yüzden asıl karar komşu günlere göre testle veriliyor.
- Veri günlük: yolcunun maç öncesinde mi sonrasında mı geldiğini ayıramıyoruz. İBB'nin saatlik toplu taşıma veri seti hat düzeyinde ve aylık 1-1,8 GB; bu çalışmada kullanılmadı.
- Maç günü istasyon kapatma ya da ek sefer kararları için geçmişe dönük bir veri seti bulunamadı (Metro İstanbul duyuru servisi sadece güncel duyuruları veriyor). Bu yüzden ek seferin etkisi ayrı ölçülemedi.
- Bu ek bir mekanizma analizi; H1'in ana sonucunu değiştirmez.
