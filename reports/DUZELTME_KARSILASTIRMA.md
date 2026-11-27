# Beşiktaş koordinat düzeltmesi: önce / sonra

Düzeltme (27.11.2026): Beşiktaş stadyumu (41,0391; 29,0073) yerine (41,03917; 28,99417) alındı. Eski nokta stadyumun ~1,1 km doğusundaydı ve içinde yol olmayan bir hücreye (sxk9kn) düşüyordu; Beşiktaş'ın halka 0'ı boştu ve halka 0-1 alanı bir hücre sütunu (~1 km) doğuya kaymıştı: doğudaki 3 hücre içerde, batıdaki 3 hücre (Taksim/Maçka tarafı) dışarıdaydı. Ayrıntı: `src/collect_ibb.py`.

Önce: `C:\Users\merve\Documents\yedek_bjk_oncesi\processed`  
Sonra: `C:\Users\merve\Documents\GitHub\football-traffic-istanbul\data\processed`

## Sabit paneldeki hücre sayısı (önce → sonra)

| Stadyum | Halka 0 | Halka 1 | Halka 2 | Toplam |
|---|---|---|---|---|
| FB | 1 → 1 | 8 → 8 | 14 → 14 | 23 → 23 |
| BJK | 0 → 1 | 5 → 5 | 15 → 14 | 20 → 20 |
| GS | 1 → 1 | 7 → 7 | 14 → 14 | 22 → 22 |
| IBFK | 1 → 1 | 5 → 5 | 9 → 9 | 15 → 15 |
| KAS | 1 → 1 | 8 → 8 | 12 → 12 | 21 → 21 |

## Analize giren maç sayısı (Faz 1 kuralı)

| Stadyum | H1 örneklemi (önce) | H1 örneklemi (sonra) |
|---|---|---|
| BJK | 55 | 55 |
| FB | 56 | 56 |
| GS | 58 | 58 |
| IBFK | 58 | 58 |
| KAS | 56 | 56 |
| Total | 283 | 283 |

## H1 regresyonu: tüm senaryolar (M1_main ana sonuç)

| Senaryo | Pencere | Önce: etki % [%95 GA] | Sonra: etki % [%95 GA] | Fark (puan) | Holm p (sonra) | Maç (önce → sonra) |
|---|---|---|---|---|---|---|
| M0_no_covariates | maç öncesi | -4,62 [-5,78; -3,45] | -4,84 [-5,94; -3,72] | -0,21 | <0,0001 | 276 → 276 |
| M0_no_covariates | maç sırası | -2,57 [-3,69; -1,43] | -3,29 [-4,27; -2,30] | -0,72 | <0,0001 | 276 → 276 |
| M0_no_covariates | maç sonrası | -9,16 [-10,65; -7,65] | -10,45 [-11,93; -8,95] | -1,29 | <0,0001 | 276 → 276 |
| M1_main | maç öncesi | -4,75 [-5,90; -3,60] | -4,95 [-6,04; -3,85] | -0,19 | <0,0001 | 276 → 276 |
| M1_main | maç sırası | -2,68 [-3,80; -1,54] | -3,38 [-4,35; -2,40] | -0,70 | <0,0001 | 276 → 276 |
| M1_main | maç sonrası | -9,25 [-10,72; -7,75] | -10,52 [-11,99; -9,03] | -1,27 | <0,0001 | 276 → 276 |
| M1_kmh_scale (km/s) | maç öncesi | -1,28 [-1,65; -0,92] | -1,32 [-1,68; -0,97] | -0,04 | <0,0001 | 276 → 276 |
| M1_kmh_scale (km/s) | maç sırası | -1,11 [-1,52; -0,70] | -1,25 [-1,64; -0,87] | -0,14 | <0,0001 | 276 → 276 |
| M1_kmh_scale (km/s) | maç sonrası | -3,36 [-4,00; -2,72] | -3,64 [-4,27; -3,00] | -0,27 | <0,0001 | 276 → 276 |
| R_unweighted | maç öncesi | -5,44 [-6,62; -4,24] | -5,49 [-6,63; -4,34] | -0,05 | <0,0001 | 276 → 276 |
| R_unweighted | maç sırası | -3,19 [-4,25; -2,11] | -3,64 [-4,62; -2,64] | -0,45 | <0,0001 | 276 → 276 |
| R_unweighted | maç sonrası | -9,59 [-11,12; -8,04] | -10,56 [-12,06; -9,04] | -0,97 | <0,0001 | 276 → 276 |
| R_cluster_month | maç öncesi | -4,75 [-6,04; -3,46] | -4,95 [-6,23; -3,65] | -0,19 | <0,0001 | 276 → 276 |
| R_cluster_month | maç sırası | -2,68 [-3,91; -1,43] | -3,38 [-4,45; -2,30] | -0,70 | <0,0001 | 276 → 276 |
| R_cluster_month | maç sonrası | -9,25 [-11,28; -7,17] | -10,52 [-12,54; -8,45] | -1,27 | <0,0001 | 276 → 276 |
| R_drop_2020_21 | maç öncesi | -5,72 [-7,03; -4,39] | -6,14 [-7,40; -4,86] | -0,42 | <0,0001 | 217 → 217 |
| R_drop_2020_21 | maç sırası | -3,30 [-4,54; -2,04] | -4,20 [-5,30; -3,08] | -0,90 | <0,0001 | 217 → 217 |
| R_drop_2020_21 | maç sonrası | -11,29 [-12,98; -9,57] | -12,83 [-14,48; -11,14] | -1,54 | <0,0001 | 217 → 217 |
| R_keep_event_controls | maç öncesi | -4,73 [-5,84; -3,60] | -4,94 [-6,00; -3,87] | -0,21 | <0,0001 | 283 → 283 |
| R_keep_event_controls | maç sırası | -2,69 [-3,78; -1,58] | -3,37 [-4,33; -2,41] | -0,69 | <0,0001 | 283 → 283 |
| R_keep_event_controls | maç sonrası | -9,15 [-10,59; -7,68] | -10,48 [-11,92; -9,01] | -1,33 | <0,0001 | 283 → 283 |
| R_include_overlap | maç öncesi | -4,69 [-5,81; -3,56] | -4,81 [-5,88; -3,73] | -0,12 | <0,0001 | 286 → 286 |
| R_include_overlap | maç sırası | -2,63 [-3,73; -1,53] | -3,29 [-4,24; -2,32] | -0,65 | <0,0001 | 286 → 286 |
| R_include_overlap | maç sonrası | -9,01 [-10,44; -7,55] | -10,37 [-11,81; -8,92] | -1,37 | <0,0001 | 286 → 286 |
| R_controls_2weeks | maç öncesi | -3,49 [-5,29; -1,67] | -4,06 [-5,78; -2,30] | -0,57 | <0,0001 | 112 → 112 |
| R_controls_2weeks | maç sırası | -3,41 [-5,24; -1,55] | -4,12 [-5,79; -2,43] | -0,71 | <0,0001 | 112 → 112 |
| R_controls_2weeks | maç sonrası | -8,45 [-10,92; -5,91] | -10,11 [-12,57; -7,57] | -1,65 | <0,0001 | 112 → 112 |
| R_ring2_spillover | maç öncesi | -2,27 [-3,03; -1,50] | -2,44 [-3,23; -1,65] | -0,17 | <0,0001 | 276 → 276 |
| R_ring2_spillover | maç sırası | -0,81 [-1,54; -0,07] | -0,67 [-1,44; 0,10] | 0,13 | 0,0440 | 276 → 276 |
| R_ring2_spillover | maç sonrası | -4,15 [-5,05; -3,23] | -3,69 [-4,61; -2,77] | 0,45 | <0,0001 | 276 → 276 |
| placebo_minus24 | maç öncesi | -0,82 [-1,79; 0,16] | -0,99 [-2,01; 0,05] | -0,17 | 0,1220 | 137 → 137 |
| placebo_minus24 | maç sırası | -0,52 [-1,58; 0,55] | -0,54 [-1,61; 0,55] | -0,01 | 0,3292 | 137 → 137 |
| placebo_minus24 | maç sonrası | -0,65 [-1,42; 0,14] | -0,80 [-1,55; -0,04] | -0,15 | 0,1156 | 137 → 137 |
| placebo_plus24 | maç öncesi | -1,21 [-2,48; 0,08] | -1,63 [-2,90; -0,35] | -0,43 | 0,0387 | 144 → 144 |
| placebo_plus24 | maç sırası | -1,01 [-2,13; 0,11] | -1,42 [-2,58; -0,24] | -0,40 | 0,0387 | 144 → 144 |
| placebo_plus24 | maç sonrası | -0,13 [-1,28; 1,04] | -0,59 [-1,71; 0,54] | -0,47 | 0,3048 | 144 → 144 |
| away_match | maç öncesi | -0,78 [-1,67; 0,11] | -0,92 [-1,76; -0,07] | -0,14 | 0,1040 | 251 → 251 |
| away_match | maç sırası | 0,41 [-0,48; 1,31] | 0,35 [-0,54; 1,24] | -0,07 | 0,4968 | 251 → 251 |
| away_match | maç sonrası | -0,53 [-1,43; 0,37] | -0,48 [-1,29; 0,34] | 0,05 | 0,4968 | 251 → 251 |

## Stadyum bazında M1 etkisi (%, önce → sonra)

| Stadyum | maç öncesi | maç sırası | maç sonrası |
|---|---|---|---|
| FB | -11,96 → **-11,90** | -4,42 → **-4,37** | -14,79 → **-14,76** |
| BJK | -1,33 → **-2,48** | 1,35 → **-2,50** | -7,77 → **-14,40** |
| GS | -8,13 → **-8,13** | -8,12 → **-8,12** | -20,37 → **-20,37** |
| IBFK | -0,12 → **-0,11** | -0,10 → **-0,11** | -0,20 → **-0,20** |
| KAS | -1,85 → **-1,82** | -1,80 → **-1,75** | -1,36 → **-1,31** |

## Permütasyon testi

| Pencere | Etki % (önce → sonra) | Permütasyon p (önce → sonra) |
|---|---|---|
| maç öncesi | -4,75 → -4,95 | 0,0005 → 0,0005 |
| maç sırası | -2,68 → -3,38 | 0,0005 → 0,0005 |
| maç sonrası | -9,25 → -10,52 | 0,0005 → 0,0005 |

## Mesafe bantları (%, önce → sonra)

| Mesafe | Hücre (önce → sonra) | maç öncesi | maç sırası | maç sonrası |
|---|---|---|---|---|
| <1 km | 20 → 20 | -9,51 → -9,09 | -4,13 → -5,09 | -12,74 → -13,77 |
| 1-2 km | 43 → 44 | -2,79 → -3,37 | -0,66 → -0,57 | -3,34 → -3,37 |
| 2+ km | 14 → 15 | -0,86 → -0,84 | -0,54 → -0,42 | -3,97 → -3,10 |

## Seyirci doz-etki (stadyum içi)

| Pencere | 10 bin seyirci başına etki, puan (önce → sonra) |
|---|---|
| maç öncesi | -2,02 → -1,66 |
| maç sırası | -2,25 → -2,19 |
| maç sonrası | -5,73 → -5,68 |

## LightGBM tahmin hatası (km/s, iki test yılı birlikte)

| Alt küme | Model | MAE önce | MAE sonra |
|---|---|---|---|
| Maç penceresi (-3..+3) | B0 tarihsel ortalama | 4,673 | 4,681 |
| Maç penceresi (-3..+3) | B1 geçen hafta aynı saat | 4,005 | 3,969 |
| Maç penceresi (-3..+3) | LightGBM + maç bilgisi | 2,351 | 2,348 |
| Maç penceresi (-3..+3) | LightGBM, maç bilgisi yok | 3,670 | 3,614 |
| Maç sonrası (+2..+3) | B0 tarihsel ortalama | 6,515 | 6,729 |
| Maç sonrası (+2..+3) | B1 geçen hafta aynı saat | 5,843 | 5,930 |
| Maç sonrası (+2..+3) | LightGBM + maç bilgisi | 3,502 | 3,464 |
| Maç sonrası (+2..+3) | LightGBM, maç bilgisi yok | 5,782 | 5,910 |
| Maçsız saatler | B0 tarihsel ortalama | 2,348 | 2,221 |
| Maçsız saatler | B1 geçen hafta aynı saat | 2,220 | 2,078 |
| Maçsız saatler | LightGBM + maç bilgisi | 1,595 | 1,497 |
| Maçsız saatler | LightGBM, maç bilgisi yok | 1,618 | 1,501 |
| Tüm saatler | B0 tarihsel ortalama | 2,386 | 2,260 |
| Tüm saatler | B1 geçen hafta aynı saat | 2,243 | 2,102 |
| Tüm saatler | LightGBM + maç bilgisi | 1,607 | 1,511 |
| Tüm saatler | LightGBM, maç bilgisi yok | 1,654 | 1,536 |

## LightGBM: maç bilgisinin maç başına kazancı

| Grup | Maç bilgisinin kazancı % (önce → sonra) | İyileşen maç payı (önce → sonra) |
|---|---|---|
| BJK | 15,3 → 20,9 | 0,82 → 0,88 |
| FB | 48,5 → 47,7 | 1,00 → 1,00 |
| GS | 43,7 → 43,1 | 0,97 → 0,95 |
| IBFK | 3,3 → -0,5 | 0,69 → 0,41 |
| KAS | 10,7 → -2,2 | 0,64 → 0,53 |
| Tümü | 36,0 → 35,0 | 0,83 → 0,76 |

## Üç yöntemde maç bilgisinin kazancı

| Yöntem | Maç bilgisinin kazancı % (önce → sonra) |
|---|---|
| LightGBM | 36,0 → 35,0 |
| Random Forest | 6,0 → 6,1 |
| Ridge | 19,7 → 21,2 |
