# Konserler ve stadyum çevresi trafiği

*`src/model_concerts.py` tarafından üretildi. Sayıların hepsi `data/processed/konser_*.csv` dosyalarında.*

## Veri

- Konser listesi: setlist.fm (27.11.2026'da okundu), `data/external/concerts_setlistfm_2021_2025.csv`. setlist.fm hayranların doldurduğu bir arşiv; ücretsiz belediye konserleri ve küçük konserler çoğunlukla eksik. Bu yüzden "konsersiz" sayılan bazı akşamlarda aslında konser olabilir: konser etkileri alt sınır gibi okunmalı.
- Konser saati setlist.fm'de çoğunlukla yok; başlama 21:00 kabul edildi. Konser akşamı = 18:00-00:59 (maçtaki -3..+3 penceresinin 21:00 için karşılığı).
- Mekan, geohash-6 hücresi bir stadyumun halka 0-2'sindeyse o stadyuma bağlandı:

| Mekan | Hücre | Stadyum | Halka | Uzaklık (km) | Koordinat kaynağı |
|---|---|---|---|---|---|
| KüçükÇiftlik Park | `sxk97z` | BJK | 1 | 0,43 | Wikidata Q6018925 |
| KüçükÇiftlik Park | `sxk97z` | KAS | 2 | 2,06 | Wikidata Q6018925 |
| Harbiye Cemil Topuzlu Açıkhava Tiyatrosu | `sxk9e8` | BJK | 2 | 0,81 | Wikidata Q5058732 |
| Beşiktaş stadyumu (konser) | `sxk97y` | BJK | 0 | 0,00 | collect_ibb.STADIUMS |
| Beşiktaş stadyumu (konser) | `sxk97y` | KAS | 2 | 1,95 | collect_ibb.STADIUMS |
| UNIQ İstanbul | `sxk9u5` | GS | 2 | 1,56 | OpenStreetMap (Nominatim) |
| Volkswagen Arena | `sxk9u5` | GS | 2 | 1,60 | Wikidata Q24298851 |
| Turkcell Vadi / Vadistanbul | `sxk9ge` | GS | 1 | 0,58 | Wikidata Q119167095 |

Fenerbahçe, Başakşehir ve Kasımpaşa'nın halka 0-1'inde setlist.fm'de kaydı olan büyük bir konser mekanı yok.

## 1. Konserin kendi etkisi (maçsız konser akşamları)

Maçsız konser akşamları sahte maç gibi ele alındı ve M1 ile aynı model kuruldu (aynı hafta günü ±4 hafta kontrol günleri, hücre x saat sabit etkileri, hava ve takvim değişkenleri). Etki, stadyumun halka 0-1 hücrelerinde ölçülüyor. p değerleri iki yönlü, Holm düzeltmeli (her mekan grubunda 3 pencere).

Konser akşamlarının ayıklanması (`reason` boş = temiz):

| Grup | temiz | actual_stadium_match_day | holiday_or_arife | other_venue_same_evening | stadium_event_day |
|---|---|---|---|---|---|
| Stadyumun kendisinde konser → Beşiktaş | 3 | 1 | 0 | 0 | 0 |
| Harbiye Açıkhava → Beşiktaş | 44 | 5 | 3 | 1 | 2 |
| KüçükÇiftlik Park → Beşiktaş | 46 | 19 | 2 | 1 | 0 |
| Maslak (UNIQ, VW Arena, Vadi) → Seyrantepe | 57 | 9 | 2 | 0 | 5 |

Temiz akşamlardan kaçı kontrol günüyle eşleşti (en az 3 kontrol günü gerekiyor):

- **Maçlarla aynı kural: herhangi bir stadyumda maç olan günler ve bütün konser günleri kontrol olamaz:** KüçükÇiftlik Park → Beşiktaş 24/46, Harbiye Açıkhava → Beşiktaş 29/44, Stadyumun kendisinde konser → Beşiktaş 0/3, Maslak (UNIQ, VW Arena, Vadi) → Seyrantepe 17/57
- **Geniş kural: sadece bu stadyumda (veya ortak hücreli komşusunda) maç olan günler ve bu stadyuma bağlı mekanlardaki konser günleri kontrol olamaz:** KüçükÇiftlik Park → Beşiktaş 36/46, Harbiye Açıkhava → Beşiktaş 37/44, Stadyumun kendisinde konser → Beşiktaş 0/3, Maslak (UNIQ, VW Arena, Vadi) → Seyrantepe 43/57

Ana sonuç maçlarla aynı kuraldır. Bu kural hafta sonu akşamlarının çoğunu (bir stadyumda maç olduğu için) dışarıda bıraktığı için örneklem küçülüyor; geniş kural daha çok akşamı tutuyor ama kontrol günlerinde başka bir stadyumda maç olabiliyor.

| Mekan grubu | Kural | Pencere | Akşam | Etki % [%95 GA] | Holm p | Daha yavaş akşam payı | İşaret testi p |
|---|---|---|---|---|---|---|---|
| KüçükÇiftlik Park → Beşiktaş | aynı | Konser öncesi (18-20) | 22 | -3,7 [-6,7; -0,6] | 0,0425 | %68 | 0,1338 |
| KüçükÇiftlik Park → Beşiktaş | aynı | Konser sırası (21-22) | 22 | -0,2 [-1,8; 1,4] | 0,8340 | %45 | 0,8318 |
| KüçükÇiftlik Park → Beşiktaş | aynı | Konser sonrası (23-00) | 22 | -5,9 [-8,5; -3,2] | <0,0001 | %86 | 0,0009 |
| KüçükÇiftlik Park → Beşiktaş | geniş | Konser öncesi (18-20) | 34 | -2,5 [-5,2; 0,3] | 0,1674 | %68 | 0,0576 |
| KüçükÇiftlik Park → Beşiktaş | geniş | Konser sırası (21-22) | 34 | -0,5 [-1,9; 1,0] | 0,5145 | %56 | 0,6076 |
| KüçükÇiftlik Park → Beşiktaş | geniş | Konser sonrası (23-00) | 34 | -4,9 [-7,3; -2,4] | 0,0004 | %76 | 0,0029 |
| Harbiye Açıkhava → Beşiktaş | aynı | Konser öncesi (18-20) | 29 | 2,1 [-0,4; 4,8] | 0,1763 | %38 | 0,2649 |
| Harbiye Açıkhava → Beşiktaş | aynı | Konser sırası (21-22) | 29 | 1,7 [-0,2; 3,5] | 0,1763 | %31 | 0,0614 |
| Harbiye Açıkhava → Beşiktaş | aynı | Konser sonrası (23-00) | 29 | -1,7 [-3,3; 0,1] | 0,1763 | %62 | 0,2649 |
| Harbiye Açıkhava → Beşiktaş | geniş | Konser öncesi (18-20) | 37 | 1,6 [-0,8; 4,1] | 0,1980 | %38 | 0,1877 |
| Harbiye Açıkhava → Beşiktaş | geniş | Konser sırası (21-22) | 37 | 1,4 [-0,1; 2,9] | 0,1408 | %32 | 0,0470 |
| Harbiye Açıkhava → Beşiktaş | geniş | Konser sonrası (23-00) | 37 | -1,5 [-3,0; -0,0] | 0,1302 | %59 | 0,3240 |
| Maslak (UNIQ, VW Arena, Vadi) → Seyrantepe | aynı | Konser öncesi (18-20) | 17 | 3,2 [-0,7; 7,2] | 0,3391 | %47 | 1,0000 |
| Maslak (UNIQ, VW Arena, Vadi) → Seyrantepe | aynı | Konser sırası (21-22) | 17 | 0,6 [-2,3; 3,6] | 0,7320 | %35 | 0,3323 |
| Maslak (UNIQ, VW Arena, Vadi) → Seyrantepe | aynı | Konser sonrası (23-00) | 17 | -2,8 [-8,5; 3,3] | 0,7320 | %41 | 0,6291 |
| Maslak (UNIQ, VW Arena, Vadi) → Seyrantepe | geniş | Konser öncesi (18-20) | 43 | -1,2 [-3,7; 1,4] | 0,6495 | %65 | 0,0660 |
| Maslak (UNIQ, VW Arena, Vadi) → Seyrantepe | geniş | Konser sırası (21-22) | 43 | -0,9 [-2,6; 0,9] | 0,6495 | %53 | 0,7608 |
| Maslak (UNIQ, VW Arena, Vadi) → Seyrantepe | geniş | Konser sonrası (23-00) | 43 | -2,9 [-5,7; 0,1] | 0,1675 | %58 | 0,3604 |

![Konser akşamları, saat saat](figures/konser_saatlik.png)

## 2. H1 sonucu konserlere karşı sağlam mı?

- H1 örneklemindeki 283 maçtan **11** tanesinin penceresi (-3..+3) bir konser akşamına değiyor.
- 1343 kontrol gününden **51** tanesinin penceresi bir konser akşamına değiyor.

Kontrol: buradaki M1_main, `model_h1.py` sonucuyla en fazla 0.0e+00 puan farklı (aynı model).

| Senaryo | Pencere | Maç | Etki % [%95 GA] | Holm p (tek yönlü) |
|---|---|---|---|---|
| M1 (ana sonuç) | pre | 276 | -4,95 [-6,04; -3,85] | <0,0001 |
| M1 (ana sonuç) | during | 276 | -3,38 [-4,35; -2,40] | <0,0001 |
| M1 (ana sonuç) | post | 276 | -10,52 [-11,99; -9,03] | <0,0001 |
| Konserli kontrol günleri çıkarıldı | pre | 267 | -4,94 [-6,07; -3,81] | <0,0001 |
| Konserli kontrol günleri çıkarıldı | during | 267 | -3,43 [-4,43; -2,42] | <0,0001 |
| Konserli kontrol günleri çıkarıldı | post | 267 | -10,39 [-11,89; -8,86] | <0,0001 |
| Konserli maçlar çıkarıldı | pre | 266 | -4,86 [-5,98; -3,73] | <0,0001 |
| Konserli maçlar çıkarıldı | during | 266 | -3,29 [-4,27; -2,29] | <0,0001 |
| Konserli maçlar çıkarıldı | post | 266 | -10,37 [-11,86; -8,86] | <0,0001 |
| İkisi birden | pre | 259 | -4,85 [-5,99; -3,69] | <0,0001 |
| İkisi birden | during | 259 | -3,29 [-4,30; -2,27] | <0,0001 |
| İkisi birden | post | 259 | -10,25 [-11,77; -8,72] | <0,0001 |
| Modele "konser akşamı" değişkeni eklendi | pre | 276 | -4,95 [-6,04; -3,85] | <0,0001 |
| Modele "konser akşamı" değişkeni eklendi | during | 276 | -3,37 [-4,34; -2,39] | <0,0001 |
| Modele "konser akşamı" değişkeni eklendi | post | 276 | -10,52 [-11,99; -9,02] | <0,0001 |

"Konser akşamı" değişkeninin kendi katsayısı: -2,44% (iki yönlü p = 0,0088).

Stadyum bazında (maç sonrası penceresi, %):

| Stadyum | M1 (ana sonuç) | Konserli kontrol günleri çıkarıldı | Konserli maçlar çıkarıldı | İkisi birden |
|---|---|---|---|---|
| FB | -14,76 (n=55) | -14,78 (n=55) | -14,75 (n=55) | -14,77 (n=55) |
| BJK | -14,40 (n=53) | -14,26 (n=50) | -14,32 (n=51) | -14,29 (n=49) |
| GS | -20,37 (n=57) | -20,16 (n=55) | -19,86 (n=54) | -19,60 (n=52) |
| IBFK | -0,20 (n=58) | -0,20 (n=58) | -0,20 (n=58) | -0,21 (n=58) |
| KAS | -1,31 (n=53) | -0,99 (n=49) | -1,17 (n=48) | -0,91 (n=45) |

## 3. Konser bilgisi tahmini iyileştiriyor mu? (LightGBM)

ML-M = `ml_predict.py`'deki LightGBM + maç bilgisi. ML-MK = aynı model + konser özellikleri (`concert_here`, `concert_rel` = 21:00'e göre saat, `concert_ring`). Aynı iki test yılı (2023; 2024-01..2025-01), aynı ayarlar ve erken durdurma kuralı. İkisi de 3 farklı tohumla eğitildi; tablo tohumların ortalama tahminini, parantez tek tohumların en iyi ve en kötü MAE'sini gösteriyor (rastgelelikten gelen oynama bu aralık kadar). Tohumların ortalaması tek tohumların hepsinden biraz iyi çıkabilir (küçük bir topluluk etkisi); iki model de aynı şekilde ortalandığı için karşılaştırma adil. Kontrol: ilk tohumla ML-M, `ml_predictions.csv` ile en fazla 0.0e+00 km/s farklı.

| Alt küme | Model | Saat | MAE [tek tohum aralığı] | RMSE | Yanlılık |
|---|---|---|---|---|---|
| Tüm saatler | LightGBM + maç bilgisi | 84,594 | 1,504 [1,511; 1,518] | 2,269 | 0,24 |
| Tüm saatler | LightGBM + maç + konser bilgisi | 84,594 | 1,499 [1,499; 1,519] | 2,274 | 0,25 |
| Konser akşamı (18-00), maçsız | LightGBM + maç bilgisi | 976 | 1,735 [1,729; 1,770] | 2,628 | 0,34 |
| Konser akşamı (18-00), maçsız | LightGBM + maç + konser bilgisi | 976 | 1,687 [1,674; 1,726] | 2,583 | 0,29 |
| Konser akşamı, mekan halka 0-1, maçsız | LightGBM + maç bilgisi | 262 | 1,726 [1,727; 1,756] | 2,696 | 0,64 |
| Konser akşamı, mekan halka 0-1, maçsız | LightGBM + maç + konser bilgisi | 262 | 1,663 [1,635; 1,694] | 2,631 | 0,57 |
| Maç penceresi (-3..+3) | LightGBM + maç bilgisi | 1,231 | 2,371 [2,348; 2,435] | 3,537 | 1,13 |
| Maç penceresi (-3..+3) | LightGBM + maç + konser bilgisi | 1,231 | 2,346 [2,333; 2,387] | 3,482 | 1,14 |
| Maç + konser aynı saatte | LightGBM + maç bilgisi | 62 | 2,747 [2,738; 2,869] | 4,172 | 2,02 |
| Maç + konser aynı saatte | LightGBM + maç + konser bilgisi | 62 | 2,652 [2,674; 2,708] | 3,992 | 1,85 |
| Konsersiz, maçsız saatler | LightGBM + maç bilgisi | 80,302 | 1,488 [1,495; 1,501] | 2,240 | 0,23 |
| Konsersiz, maçsız saatler | LightGBM + maç + konser bilgisi | 80,302 | 1,484 [1,484; 1,504] | 2,248 | 0,24 |

Konser akşamı bazında (maçsız akşamlar, en az 4 saat):

| Grup | Akşam | MAE ML-M | MAE ML-MK | Kazanç km/s [%95 GA] | Kazanç % | İyileşen akşam | Wilcoxon p |
|---|---|---|---|---|---|---|---|
| Tümü | 139 | 1,717 | 1,672 | 0,045 [0,019; 0,068] | 2,6 | %69 | <0,0001 |
| BJK | 66 | 1,346 | 1,280 | 0,065 [0,035; 0,096] | 4,9 | %77 | <0,0001 |
| GS | 39 | 2,947 | 2,931 | 0,016 [-0,048; 0,077] | 0,5 | %51 | 0,2470 |
| KAS | 34 | 1,028 | 0,990 | 0,039 [0,005; 0,070] | 3,8 | %74 | 0,0015 |

## 4. Vaka incelemesi: aynı akşam maç + konser

| Maç | Başlama | Konser (mekan, sanatçı) | H1 örneklemi | Faz 1 fark % (öncesi / sırası / sonrası) | Aynı stadyumun diğer maçları, medyan % (sonrası) |
|---|---|---|---|---|---|
| KAS: KASIMPAŞA A.Ş.–BEŞİKTAŞ A.Ş. | 03.12.2021 20:00 | KCP: Birileri | evet | 0,6 / -0,8 / 0,0 | -2,5 |
| BJK: BEŞİKTAŞ A.Ş.–ATAKAŞ HATAYSPOR | 19.03.2022 19:00 | KCP: Nekropsi | hayır | – / – / – | -12,0 |
| BJK: BEŞİKTAŞ A.Ş.–YUKATEL KAYSERİSPOR | 06.08.2022 21:45 | KCP: Pentagram | evet | -3,2 / -4,6 / -22,9 | -12,0 |
| KAS: KASIMPAŞA A.Ş.–GALATASARAY A.Ş. | 11.09.2022 20:00 | KCP: Murder King; Sabhankra | evet | -3,0 / 0,2 / -1,9 | -2,5 |
| BJK: BEŞİKTAŞ A.Ş.–MEDİPOL BAŞAKŞEHİR FK | 12.09.2022 19:00 | HARBIYE: MFÖ | evet | -0,3 / 0,4 / -22,0 | -12,0 |
| BJK: BEŞİKTAŞ A.Ş.–FENERBAHÇE A.Ş. (derbi) | 02.10.2022 20:00 | KCP: Tiamat | hayır | – / – / – | -12,0 |
| GS: GALATASARAY A.Ş.–FRAPORT TAV ANTALYASPOR | 21.01.2023 19:00 | MASLAK: Şanışer | evet | -21,5 / -16,4 / -35,2 | -23,2 |
| GS: GALATASARAY A.Ş.–KASIMPAŞA A.Ş. | 11.03.2023 19:00 | MASLAK: Şanışer | evet | -15,7 / -10,6 / -29,5 | -23,2 |
| KAS: KASIMPAŞA A.Ş.–BEŞİKTAŞ A.Ş. | 03.06.2023 19:00 | KCP: Manowar | evet | -6,0 / -19,7 / -11,3 | -2,5 |
| KAS: KASIMPAŞA A.Ş.–MKE ANKARAGÜCÜ | 12.08.2023 19:15 | KCP: Gaye Su Akyol | evet | -7,3 / 1,5 / 2,4 | -2,5 |
| BJK: BEŞİKTAŞ A.Ş.–EMS YAPI SİVASSPOR | 03.09.2023 19:15 | HARBIYE: Duman | hayır | – / – / – | -12,0 |
| GS: GALATASARAY A.Ş.–KASIMPAŞA A.Ş. | 03.11.2023 20:00 | MASLAK: Mabel Matiz | evet | -4,4 / -21,0 / -29,4 | -23,2 |
| BJK: BEŞİKTAŞ A.Ş.–ÇAYKUR RİZESPOR A.Ş. | 03.05.2024 20:00 | KCP: maNga | evet | -7,5 / -6,3 / -10,8 | -12,0 |
| KAS: KASIMPAŞA A.Ş.–BEŞİKTAŞ A.Ş. | 26.05.2024 19:00 | BJK_STADIUM: Hayko Cepkin | evet | -8,4 / 5,1 / -2,8 | -2,5 |
| GS: GALATASARAY A.Ş.–İKAS EYÜPSPOR | 01.12.2024 19:00 | MASLAK: Adamlar; Yangın | hayır | – / – / – | -23,2 |

![Maç + konser akşamları](figures/konser_vaka.png)

## Sınırlılıklar

- setlist.fm eksik: ücretsiz belediye konserleri, festivaller ve küçük konserler büyük ölçüde yok. İBB'nin açık veri portalında konser/etkinlik takvimi bulunmuyor.
- Konser saati bilinmiyor (21:00 varsayımı); seyirci sayısı bilinmiyor.
- Mekanlar halka 1-2'de; etkiyi stadyumun halka 0-1 hücrelerinde ölçüyoruz, yani mekanın tam çevresini değil, maç analiziyle aynı alanı.
