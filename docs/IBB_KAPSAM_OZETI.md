# İBB trafik verisi: kapsam ve kalite özeti

*07.11.2026 · `collect_ibb.py run` ile indirilen 61 ayın (Ocak 2020 → Ocak 2025) `coverage_YYYYMM.json` raporlarından çıkarıldı.
Faz 1 raporundaki "Dataset overview" ve "Data quality" bölümlerinin kaynağı.*

## Kısaca
| | |
|---|---|
| Ay sayısı | **61 / 61** (portalda arada eksik ay yok) |
| Ham satır | **99,6 milyon** |
| Ham boyut → yedek | 7,47 GB → **1,36 GB** (.gz, 61 dosyanın hepsi SHA-256 ile doğrulandı) |
| Saat kapsamı | **42.679 / 44.592 saat (%95,7)** |
| Tamamen eksik gün | **46** |
| Stadyum hücrelerinde tekrar eden satır | 0 |
| Stadyum hücrelerinde 0 veya ≥200 km/s hız | 0 |

## Zayıf aylar (%90'ın altında kapsam)
| Ay | Kapsam | Not |
|---|---|---|
| **2024-01** | **%55** | 12 gün tamamen eksik. Sezon ortası, maç kaybı en çok burada olacak. |
| **2024-12** | **%72** | 6 gün tamamen eksik, 10 gün kısmi. Sezon ortası. |
| 2021-06 | %81 | 15–18 Haziran eksik. Lig yok (sezon Mayıs'ta bitti). |
| 2022-06, 2023-08, 2023-12 | %87 | |
| 2023-10 | %89 | 2, 5, 14 Ekim eksik. |

Kontrol günü kuralı (kapsam < %80 olan günü çıkar) ve "maç penceresini asla doldurma" kararı gereği bu aylardaki bazı maçlar analizden çıkacak.
Kaç maç çıktığı Emre'nin fikstür verisi gelince sayılıp raporda tablo hâlinde verilecek.

## Saat dilimi: 61 ayın hepsinde kontrol edildi
**Yöntem:** Her ay için hafta içi (Salı–Perşembe) şehir geneli saatlik ortalama hız profili çıkarıldı. Bu profil, 2023–2025 aylarının medyan profiliyle
−4…+4 saat kaydırılarak karşılaştırıldı (korelasyon). Veri bir ayda UTC olsaydı, en iyi kayma **3 saat** çıkardı ve akşam en yavaş saat 18 yerine 15 olurdu.

**Sonuç:** Hiçbir ayda 3 saatlik kayma yok. Normal aylarda akşam en yavaş saat **18**, sabah en yavaş saat **8**. Türkiye 2016'dan beri yaz saati
uygulamadan sürekli UTC+3'te olduğu için yaz/kış farkı da yok. **Tüm dönem yerel saat (Europe/Istanbul) kabul edildi.**

±1–2 saatlik sapmalar sadece şu dönemlerde görülüyor ve hepsinin bilinen bir nedeni var:
- **Pandemi kısıtlamaları:** Nisan–Haziran 2020, Nisan–Mayıs 2021. Akşam sokağa çıkma yasakları akşam trafiğini öne çekiyor. Nisan 2020'de korelasyon 0,70'e kadar düşüyor, ama o dönemde lig zaten ertelenmişti.
- **Ramazan:** Nisan 2024. İftar öncesi trafik öne kayıyor.
- **Yaz ayları (Temmuz–Ağustos):** Okul ve iş tatili sabah zirvesini düzleştiriyor. 2023'te de aynı, yani pandemiye özgü değil.

Bu dönemler zaten H5 (pandemi) uyarısında ve Faz 2'deki Ramazan/okul tatili değişkenlerinde ele alınıyor.

## Hücre seti zaman içinde sabit mi?
Her stadyum halkasında veride bulunan hücre sayısı (61 ayın kaçında):

| Stadyum | Halka 0 | Halka 1 | Halka 2 |
|---|---|---|---|
| FB | 1/1 (61 ay) | 8/8 (61) | 14/16 (60), 15/16 (1) |
| BJK | **0/1** (60), 1/1 (1) | 6/8 (60), 8/8 (1) | 15/16 (60), 16/16 (1) |
| GS | 1/1 (61) | 7/8 (61) | 14/16 (60), 16/16 (1) |
| IBFK | 1/1 (61) | **5/8 (42), 6/8 (18)**, 7/8 (1) | 10/16 (60), 15/16 (1) |
| KAS | 1/1 (61) | 8/8 (61) | 12/16 (60), 16/16 (1) |

- **Haziran 2021 istisnası:** 19 Haziran'dan ay sonuna kadar İBB veride ~2.450 yerine **~5.000 hücre** var (Beşiktaş'ın kendi hücresi bile görünüyor).
  Temmuz'da eski hâline dönüyor. Bu dönemde lig maçı yok, sadece şehir geneli ortalamayı etkiliyor.
- **Başakşehir'de bir hücre** halka 1'de bazı aylarda var, bazılarında yok.

### Karar (07.11, Merve + Emre): sabit hücre paneli
Her stadyum için yalnızca **saatlerin en az %80'inde verisi olan hücreler** kullanılır. Böylece maç günü ve kontrol günleri aynı hücrelerle karşılaştırılır.

- **Payda:** İBB verisinin tamamındaki saatler (01.01.2020–31.01.2025, 44.592 saat). Analiz dönemi (01.08.2020–31.01.2025, 39.480 saat) payda alındığında da panel aynı.
- **Panelin eşiğe duyarlılığı:** Panel %72–88 (tüm dönem) ve %78–89 (analiz dönemi) arasındaki her eşikte birebir aynı. Bu, *etki sonuçlarının* eşiğe duyarsız olduğu anlamına gelmez. O iddia ancak analiz %70 ve %90 ile tekrarlanırsa kurulabilir.
- Panel, seçilen hücrelerdeki saatlik eksikleri tek başına çözmez. Onu pencere kapsamı kuralı (rehber bölüm 4) ele alır.

| Stadyum | Halka 0 | Halka 1 | Halka 2 | Toplam | H1 (halka 0+1) |
|---|---|---|---|---|---|
| FB | 1 | 8 | 14 | 23 | 9 |
| BJK | 0 | 5 | 15 | 20 | 5 |
| GS | 1 | 7 | 14 | 22 | 8 |
| IBFK | 1 | 5 | 9 | 15 | 6 |
| KAS | 1 | 8 | 12 | 21 | 9 |

Panel dışı kalanlar: Haziran 2021'deki geçici hücreler (her biri yalnızca 1 saat), BJK `sxk9kq` (%30), IBFK `sxk9bj` (%71, medyan 94 km/s) ve `sxk3zm` (%23).

### Karar (07.11): BJK–KAS ortak hücreleri
6 ortak hücre (`sxk97s, t, w, x, y, z`) iki stadyumda da kullanılır. İki takımın aynı gün iç saha oynadığı 8 tarih (16 maç) `overlap_same_day = 1` ile işaretlenir, H1 ana analizinden çıkarılır ve sağlamlık kontrolünde dahil edilir.

## Ay ay kapsam
| Ay | Saat (var/olması gereken) | % | Eksik tam gün | Kısmi eksik gün sayısı |
|---|---|---|---|---|
| 2020-01 | 742/744 | 100 | – | 1 |
| 2020-02 | 658/696 | 95 | 29 | 2 |
| 2020-03 | 744/744 | 100 | – | – |
| 2020-04 | 719/720 | 100 | – | 1 |
| 2020-05 | 744/744 | 100 | – | – |
| 2020-06 | 658/720 | 91 | 06, 07 | 5 |
| 2020-07 | 743/744 | 100 | – | 1 |
| 2020-08 | 741/744 | 100 | – | 2 |
| 2020-09 | 719/720 | 100 | – | 1 |
| 2020-10 | 744/744 | 100 | – | – |
| 2020-11 | 698/720 | 97 | – | 2 |
| 2020-12 | 744/744 | 100 | – | – |
| 2021-01 | 739/744 | 99 | – | 1 |
| 2021-02 | 668/672 | 99 | – | 3 |
| 2021-03 | 743/744 | 100 | – | 1 |
| 2021-04 | 694/720 | 96 | – | 7 |
| 2021-05 | 734/744 | 99 | – | 5 |
| 2021-06 | 581/720 | 81 | 15, 16, 17, 18 | 5 |
| 2021-07 | 739/744 | 99 | – | 1 |
| 2021-08 | 741/744 | 100 | – | 2 |
| 2021-09 | 713/720 | 99 | – | 3 |
| 2021-10 | 718/744 | 97 | – | 11 |
| 2021-11 | 716/720 | 99 | – | 2 |
| 2021-12 | 735/744 | 99 | – | 2 |
| 2022-01 | 734/744 | 99 | – | 2 |
| 2022-02 | 668/672 | 99 | – | 1 |
| 2022-03 | 743/744 | 100 | – | 1 |
| 2022-04 | 678/720 | 94 | – | 4 |
| 2022-05 | 716/744 | 96 | – | 5 |
| 2022-06 | 628/720 | 87 | 07 | 8 |
| 2022-07 | 741/744 | 100 | – | 1 |
| 2022-08 | 744/744 | 100 | – | – |
| 2022-09 | 719/720 | 100 | – | 1 |
| 2022-10 | 717/744 | 96 | – | 4 |
| 2022-11 | 714/720 | 99 | – | 2 |
| 2022-12 | 737/744 | 99 | – | 2 |
| 2023-01 | 739/744 | 99 | – | 2 |
| 2023-02 | 672/672 | 100 | – | – |
| 2023-03 | 715/744 | 96 | 24 | 2 |
| 2023-04 | 685/720 | 95 | – | 4 |
| 2023-05 | 678/744 | 91 | 17 | 4 |
| 2023-06 | 678/720 | 94 | – | 10 |
| 2023-07 | 701/744 | 94 | – | 8 |
| 2023-08 | 648/744 | 87 | 07, 20, 25 | 2 |
| 2023-09 | 697/720 | 97 | – | 6 |
| 2023-10 | 663/744 | 89 | 02, 05, 14 | 3 |
| 2023-11 | 648/720 | 90 | 13, 14, 30 | – |
| 2023-12 | 648/744 | 87 | 05, 07, 14, 27 | – |
| 2024-01 | 406/744 | 55 | 02, 09, 15, 16, 17, 18, 19, 20, 21, 23, 26, 27 | 4 |
| 2024-02 | 673/696 | 97 | – | 2 |
| 2024-03 | 733/744 | 99 | – | 3 |
| 2024-04 | 711/720 | 99 | – | 1 |
| 2024-05 | 696/744 | 94 | 27, 29 | – |
| 2024-06 | 648/720 | 90 | 14, 25, 26 | – |
| 2024-07 | 744/744 | 100 | – | – |
| 2024-08 | 721/744 | 97 | – | 4 |
| 2024-09 | 720/720 | 100 | – | – |
| 2024-10 | 744/744 | 100 | – | – |
| 2024-11 | 720/720 | 100 | – | – |
| 2024-12 | 533/744 | 72 | 17, 18, 22, 28, 29, 30 | 10 |
| 2025-01 | 744/744 | 100 | – | – |

*İlk indirmede 5 ayda (2020-04, 2021-03, 2021-12, 2022-05, 2022-08) bağlantı dosyanın ortasında koptu. Script düzeltildi, bu aylar yeniden indirildi ve sorunsuz işlendi.*
