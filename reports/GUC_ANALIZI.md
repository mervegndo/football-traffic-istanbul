# Güç analizi: KAS ve IBFK'da etki çıkmaması veri azlığından mı?

`src/model_power.py` tarafından üretildi.

Tek yönlü test, alfa = 0,05, hedef güç %80. MDE = minimum saptanabilir etki: bu veriyle %80 olasılıkla anlamlı çıkacak en küçük yavaşlama. Bütün etkiler yüzde, eksi = yavaşlama.

## 1. Panel model (M1), stadyum bazında

| Stadyum | Pencere | Maç | Etki | %95 GA | p (tek yönlü) | MDE |
|---|---|---|---|---|---|---|
| GS | maç öncesi | 57 | %-8,1 | %-11,1 .. %-5,0 | < 0,0001 | %-4,1 |
| GS | maç sırasında | 57 | %-8,1 | %-10,5 .. %-5,7 | < 0,0001 | %-3,3 |
| GS | maç sonrası | 57 | %-20,4 | %-23,6 .. %-17,0 | < 0,0001 | %-5,2 |
| FB | maç öncesi | 55 | %-11,9 | %-14,1 .. %-9,6 | < 0,0001 | %-3,2 |
| FB | maç sırasında | 55 | %-4,4 | %-5,9 .. %-2,8 | < 0,0001 | %-2,0 |
| FB | maç sonrası | 55 | %-14,8 | %-17,2 .. %-12,3 | < 0,0001 | %-3,6 |
| BJK | maç öncesi | 53 | %-2,5 | %-4,5 .. %-0,5 | 0,0083 | %-2,6 |
| BJK | maç sırasında | 53 | %-2,5 | %-4,9 .. %-0,0 | 0,023 | %-3,1 |
| BJK | maç sonrası | 53 | %-14,4 | %-16,9 .. %-11,8 | < 0,0001 | %-3,7 |
| KAS | maç öncesi | 53 | %-1,8 | %-3,4 .. %-0,2 | 0,015 | %-2,1 |
| KAS | maç sırasında | 53 | %-1,8 | %-3,9 .. %0,4 | 0,057 | %-2,7 |
| KAS | maç sonrası | 53 | %-1,3 | %-3,2 .. %0,6 | 0,087 | %-2,4 |
| IBFK | maç öncesi | 58 | %-0,1 | %-0,9 .. %0,7 | 0,397 | %-1,0 |
| IBFK | maç sırasında | 58 | %-0,1 | %-1,4 .. %1,2 | 0,434 | %-1,6 |
| IBFK | maç sonrası | 58 | %-0,2 | %-1,6 .. %1,2 | 0,391 | %-1,7 |

MDE = 100 x (1 - exp(-2,486 x SE)); SE, M1'in maç kümeli standart hatası.

## 2. Faz 1 tasarımı (maç başına pencere ortalaması, Wilcoxon)

| Grup | Pencere | Maç | Medyan (%95 GA) | SD | MDE, Wilcoxon sim. | MDE, t formülü | Güç: en küçük büyük stadyum etkisi | Güç: seyirciden beklenen |
|---|---|---|---|---|---|---|---|---|
| GS | maç öncesi | 58 | %-6,8 (%-10,3 .. %-3,1) | 13,3 | %-4,1 | %-4,4 | %45 (%-2,5) | - |
| GS | maç sırasında | 58 | %-9,7 (%-13,9 .. %-5,1) | 10,2 | %-3,5 | %-3,4 | %81 (%-3,6) | - |
| GS | maç sonrası | 58 | %-23,8 (%-27,2 .. %-19,4) | 13,2 | %-5,5 | %-4,4 | %100 (%-17,3) | - |
| FB | maç öncesi | 56 | %-12,6 (%-14,0 .. %-10,2) | 9,5 | %-3,5 | %-3,2 | %60 (%-2,5) | - |
| FB | maç sırasında | 56 | %-4,0 (%-5,5 .. %-2,8) | 5,4 | %-2,0 | %-1,8 | %100 (%-3,6) | - |
| FB | maç sonrası | 56 | %-16,7 (%-18,3 .. %-13,2) | 9,8 | %-4,0 | %-3,3 | %100 (%-17,3) | - |
| BJK | maç öncesi | 55 | %-3,2 (%-5,1 .. %-0,3) | 7,6 | %-2,8 | %-2,6 | %76 (%-2,5) | - |
| BJK | maç sırasında | 55 | %-3,2 (%-7,4 .. %0,0) | 10,0 | %-3,5 | %-3,4 | %81 (%-3,6) | - |
| BJK | maç sonrası | 55 | %-12,1 (%-16,9 .. %-10,8) | 9,6 | %-3,3 | %-3,3 | %100 (%-17,3) | - |
| KAS | maç öncesi | 56 | %-2,2 (%-3,8 .. %-0,4) | 6,1 | %-2,0 | %-2,0 | %93 (%-2,5) | %11 (%-0,3) |
| KAS | maç sırasında | 56 | %-1,6 (%-2,7 .. %0,2) | 7,6 | %-2,2 | %-2,6 | %99 (%-3,6) | %11 (%-0,4) |
| KAS | maç sonrası | 56 | %-2,2 (%-3,4 .. %-0,3) | 7,1 | %-1,9 | %-2,4 | %100 (%-17,3) | %45 (%-1,2) |
| IBFK | maç öncesi | 58 | %0,2 (%-0,6 .. %0,6) | 1,9 | %-0,6 | %-0,6 | %100 (%-2,5) | %37 (%-0,3) |
| IBFK | maç sırasında | 58 | %0,1 (%-0,4 .. %0,8) | 4,3 | %-0,7 | %-1,4 | %100 (%-3,6) | %37 (%-0,4) |
| IBFK | maç sonrası | 58 | %0,8 (%-0,6 .. %1,4) | 4,5 | %-0,8 | %-1,5 | %100 (%-17,3) | %92 (%-1,0) |
| KAS, seyircili | maç öncesi | 45 | %-3,0 (%-4,6 .. %-0,5) | 5,9 | %-2,2 | %-2,2 | %87 (%-2,5) | %12 (%-0,3) |
| KAS, seyircili | maç sırasında | 45 | %-1,3 (%-4,8 .. %0,2) | 8,0 | %-2,6 | %-3,0 | %96 (%-3,6) | %11 (%-0,4) |
| KAS, seyircili | maç sonrası | 45 | %-2,5 (%-3,8 .. %-0,3) | 7,5 | %-2,1 | %-2,8 | %100 (%-17,3) | %40 (%-1,2) |
| IBFK, seyircili | maç öncesi | 44 | %0,2 (%-0,3 .. %0,7) | 1,8 | %-0,7 | %-0,7 | %100 (%-2,5) | %36 (%-0,3) |
| IBFK, seyircili | maç sırasında | 44 | %0,2 (%-0,5 .. %0,9) | 2,3 | %-0,8 | %-0,9 | %100 (%-3,6) | %27 (%-0,4) |
| IBFK, seyircili | maç sonrası | 44 | %0,6 (%-0,5 .. %1,3) | 2,2 | %-0,9 | %-0,8 | %100 (%-17,3) | %90 (%-1,0) |
| Tümü | maç öncesi | 283 | %-3,0 (%-4,1 .. %-1,4) | 9,4 | %-1,4 | %-1,4 | %100 (%-2,5) | - |
| Tümü | maç sırasında | 283 | %-2,3 (%-3,3 .. %-1,2) | 8,4 | %-1,2 | %-1,2 | %100 (%-3,6) | - |
| Tümü | maç sonrası | 283 | %-6,6 (%-10,4 .. %-4,2) | 12,2 | %-2,2 | %-1,8 | %100 (%-17,3) | - |

Simülasyon: 4000 yeniden örnekleme. Büyük stadyum etkisi = GS, FB ve BJK seyircili maçlarının o penceredeki ortalamalarından en küçüğü. d = 0'da güç her satırda %4,5-6,5 (olması gereken %5), yani simülasyon doğru kalibre.

## 3. Seyirci sayısından beklenen etki

| Stadyum | Pencere | Medyan seyirci (n) | Eğim (yüzde puan / 10.000) | Beklenen etki (%95 GA) |
|---|---|---|---|---|
| KAS | maç öncesi | 2.042 (21) | -1,66 | %-0,3 (%-0,7 .. %-0,0) |
| KAS | maç sırasında | 2.042 (21) | -2,19 | %-0,4 (%-0,7 .. %-0,2) |
| KAS | maç sonrası | 2.042 (21) | -5,68 | %-1,2 (%-1,6 .. %-0,7) |
| IBFK | maç öncesi | 1.774 (24) | -1,66 | %-0,3 (%-0,6 .. %-0,0) |
| IBFK | maç sırasında | 1.774 (24) | -2,19 | %-0,4 (%-0,6 .. %-0,2) |
| IBFK | maç sonrası | 1.774 (24) | -5,68 | %-1,0 (%-1,4 .. %-0,6) |

Eğim: model_extensions.py, stadyum içi model (E4a). Doğrusal varsayım; büyüklük sırası için.

![Güç analizi](figures/guc_analizi.png)

## Yorum

- KAS, maç sonrası (M1): etki %-1,3 (%95 GA %-3,2 .. %0,6). Bu veriyle %2,4 ve üstü bir yavaşlamayı %80 olasılıkla yakalardık. Güven aralığına göre yavaşlama en fazla %3,2 olabilir.
- IBFK, maç sonrası (M1): etki %-0,2 (%95 GA %-1,6 .. %1,2). Bu veriyle %1,7 ve üstü bir yavaşlamayı %80 olasılıkla yakalardık. Güven aralığına göre yavaşlama en fazla %1,6 olabilir.
- Büyük stadyumların en küçüğü kadar bir maç sonrası etkiyi (%-17,3) yakalama gücü (Faz 1, Wilcoxon): KAS %100, IBFK %100. Yani böyle bir etki olsaydı kaçırmazdık.
- KAS: seyirci sayısının öngördüğü maç sonrası etki %-1,2; bu, saptanabilir en küçük etkinin (%-1,9) altında (güç %45). Bu kadar küçük bir etkiyi ne gösterebiliriz ne dışlayabiliriz; büyük bir etkiyi ise dışlıyoruz.
- IBFK: seyirci sayısının öngördüğü maç sonrası etki %-1,0. Bu kadar küçük bir etkiyi bile %92 güçle yakalardık (MDE %-0,8), ama gözlenen konum %0,4. Yani IBFK için etki seyircinin öngördüğünden de küçük, pratikte sıfır.
- Sonuç: KAS ve IBFK'da etki çıkmaması 'veri yetmedi' demek değil. Büyük stadyum ölçeğinde bir etki olsaydı görürdük; olası bir etki en fazla birkaç yüzde ve bu, küçük seyirciyle tutarlı.
- Sınır: MDE gözlenen dağılıma dayanıyor; doğrusal seyirci eğimi büyük stadyumlardan geliyor ve küçük seyirciye taşınması bir varsayım.
