# Faz 2 takvim ve etkinlik değişkenleri: kaynaklar

`python src/collect_calendar_faz2.py` → `data/interim/calendar_faz2.csv` (01.08.2020–31.01.2025, gün başına bir satır)
`python src/collect_events.py` → `data/interim/events.csv`

İki script de internete bağlanmadan çalışır (tarihler kodda veya depodaki anlık görüntüde). Kaynaklar 22.11.2026'da
kontrol edildi. Bu dosya, Faz 1'in `CALENDAR_SOURCES.md` dosyasının devamıdır.

## Okul tatilleri (MEB çalışma takvimi)

Kural: aralık, okulların **kapalı olduğu ilk ve son günü** kapsar. Ara tatil ve yarıyıl tatillerinde **bitişik hafta sonları
da aralığın içindedir** (ör. 2. ara tatil Cumartesi başlar, ertesi haftanın Pazar günü biter). Yaz tatili son ders gününün
ertesi günü başlar, yeni öğretim yılının ilk ders gününden önceki Pazar biter. Bu yüzden her aralık Cumartesi başlayıp Pazar
biter; `tests/test_model_h1.py` bunu kontrol eder. Hafta sonunun kendisi bir okul etkisi değildir. Model hafta gününü
zaten sabit etkiyle (maç × hücre × saat grubu, kontrol günü aynı hafta günü) tutar.

MEB takvimi ulusaldır ve İstanbul'da da aynen uygulanır. Valiliğin kar gibi nedenlerle verdiği tek günlük tatiller
kodlanmadı (bilinen eksik). İstanbul 2023 depreminden etkilenen 10 ilden
biri olmadığı için 2022-23 yarıyılı diğer 71 ille birlikte 17.02.2023 Cuma'ya kadar uzadı, ikinci dönem 20.02.2023'te başladı.

| Aralık (dahil) | Dönem | Kaynak |
|---|---|---|
| 01.08.2020 – 30.08.2020 | 2020 yaz tatili (sonu) | [Milliyet: 2020-2021 MEB takvimi](https://www.milliyet.com.tr/galeri/okullar-ne-zaman-kapanacak-meb-2020-2021-egitim-ogretim-yili-takvimi-6363482) |
| 14.11.2020 – 22.11.2020 | 2020-21 1. ara tatil | [MEB haber 22007](https://www.meb.gov.tr/ara-tatilin-ardindan-ders-zili-23-kasim-pazartesi-gunu-uzaktan-egitimle-caliyor/haber/22007/tr) |
| 23.01.2021 – 07.02.2021 | 2020-21 yarıyıl | MEB haber 22007 |
| 10.04.2021 – 18.04.2021 | 2020-21 2. ara tatil | Milliyet: 2020-2021 MEB takvimi |
| 19.06.2021 – 05.09.2021 | 2021 yaz tatili | [TRT Haber: 2021-2022 takvimi](https://www.trthaber.com/haber/guncel/yariyil-tatili-ne-zaman-okullar-ne-zaman-kapanacak-2021-2022-egitim-ogretim-yili-takvimi-639543.html) |
| 13.11.2021 – 21.11.2021 | 2021-22 1. ara tatil | TRT Haber: 2021-2022 takvimi |
| 22.01.2022 – 06.02.2022 | 2021-22 yarıyıl | TRT Haber: 2021-2022 takvimi |
| 09.04.2022 – 17.04.2022 | 2021-22 2. ara tatil | TRT Haber: 2021-2022 takvimi |
| 18.06.2022 – 11.09.2022 | 2022 yaz tatili | [Türk Edebiyatı: 2022-2023 takvimi](https://www.turkedebiyati.org/?p=20730) |
| 12.11.2022 – 20.11.2022 | 2022-23 1. ara tatil | Türk Edebiyatı: 2022-2023 takvimi |
| 21.01.2023 – 19.02.2023 | 2022-23 yarıyıl + deprem uzatması | [Sözcü: 71 ilde ikinci dönem](https://www.sozcu.com.tr/2023/egitim/depremin-ardindan-71-ilde-ikinci-donemin-ilk-zili-yarin-calacak-7596605/) |
| 15.04.2023 – 23.04.2023 | 2022-23 2. ara tatil (Ramazan Bayramı ile birleşik) | Türk Edebiyatı: 2022-2023 takvimi |
| 17.06.2023 – 10.09.2023 | 2023 yaz tatili | [Kırklareli MEB: 2023-2024 çalışma takvimi (PDF)](https://kirklareli.meb.gov.tr/meb_iys_dosyalar/2023_08/18101216_2023-2024_CalYYma_Takvimi.pdf) |
| 11.11.2023 – 19.11.2023 | 2023-24 1. ara tatil | Kırklareli MEB PDF |
| 20.01.2024 – 04.02.2024 | 2023-24 yarıyıl | Kırklareli MEB PDF |
| 06.04.2024 – 14.04.2024 | 2023-24 2. ara tatil (Ramazan Bayramı ile birleşik) | Kırklareli MEB PDF |
| 15.06.2024 – 08.09.2024 | 2024 yaz tatili | [Türk Edebiyatı: 2024-2025 takvimi](https://www.turkedebiyati.org/2024-2025-meb-calisma-is-gunu-takvimi/) |
| 09.11.2024 – 17.11.2024 | 2024-25 1. ara tatil | Türk Edebiyatı: 2024-2025 takvimi |
| 18.01.2025 – 02.02.2025 | 2024-25 yarıyıl | Türk Edebiyatı: 2024-2025 takvimi |

Not: 2020-21 öğretim yılının büyük kısmı uzaktan eğitimle geçti. Tarihler resmi takvimden kodlandı ama bu yıl okul tatili
etkisinin zayıf olması beklenir.

## Ramazan ve iftar saati

`ramadan = 1`: ilk oruç günü … arife (son oruç günü), ikisi de dahil. 2020 ve 2025 Ramazanları analiz dönemi dışında.
Arife tarihleri Faz 1'in `calendar.csv` dosyasındaki (`holidays` paketi) Ramazan Bayramı arifesiyle aynı olmalı;
`collect_calendar_faz2.py` farklıysa durur.

| İlk oruç | Arife (son oruç) | Kaynak |
|---|---|---|
| 13.04.2021 | 12.05.2021 | [TRT Haber: 2021 Ramazan](https://www.trthaber.com/haber/guncel/ramazan-ne-zaman-basliyor-2021-ramazan-bayrami-2021-ne-zaman-543068.html) |
| 02.04.2022 | 01.05.2022 | [CNN Türk: Diyanet 2022 Ramazan başlangıcı](https://www.cnnturk.com/yasam/bu-yil-ramazan-ayi-ne-zaman-basliyor-diyanet-2022-ramazan-baslangici-hangi-gun-1760119) |
| 23.03.2023 | 20.04.2023 | [CNN Türk: Diyanet dini günler takvimi 2023](https://www.cnnturk.com/yasam/2023-ramazan-baslangici-ilk-oruc-ne-zaman-diyanet-dini-gunler-takvimi-2023) |
| 11.03.2024 | 09.04.2024 | [Habertürk: Diyanet dini günler takvimi 2024](https://www.haberturk.com/ilk-oruc-ne-zaman-tutulacak-2024-ramazan-ne-zaman-basliyor-diyanet-isleri-dini-gunler-takvimi-3663658) |

**İftar saati** = İstanbul'da gün batımı + 7 dakika.
- Gün batımı NOAA'nın basitleştirilmiş güneş konumu formülüyle hesaplanır (İstanbul 41,0082 K, 28,9784 D; Türkiye 2016'dan
  beri sabit UTC+3). Güneşin merkezi ufkun 0,833° altına indiği an alınır (kırılma + güneş yarıçapı). Doğruluğu birkaç dakika.
- Diyanet akşam (iftar) vaktine gün batımından sonra birkaç dakika temkin ekler. 7 dakika yaklaşık bir değerdir.
- Kontrol: 11.03.2024 için hesaplanan iftar 19:13, 12.05.2021 için 20:17. Model saat kutusu kullandığı için (19:00-19:59)
  birkaç dakikalık sapma sonucu değiştirmez.

## Etkinlikler (stadyumda Süper Lig dışı maçlar, şehir geneli etkinlikler)

**Kaynak:** İngilizce Wikipedia, `{{Football box}}` şablonları. 22.11.2026'da okundu, anlık görüntü
`data/external/events_wikipedia_2020_2025.csv` (159 satır) olarak depoda. Okunan sayfalar:
- 5 kulübün 2020-21 … 2024-25 sezon sayfaları (ör. "2022–23 Fenerbahçe S.K. season"),
- 2020-21 … 2024-25 Türkiye Kupası sayfaları ve 2021-2024 Süper Kupa sayfaları,
- "Turkey national football team results (2020–present)",
- 5 stadyumdan birini kullanan diğer İstanbul kulüplerinin sezon sayfaları (Eyüpspor 2024-25, İstanbulspor, Fatih
  Karagümrük, Ümraniyespor, Pendikspor).

**Kural:** Stadyum adı 5 stadyumdan biriyse ve o tarihte `matches.csv`'de o stadyumda Süper Lig maçı yoksa satır alınır.
Wikipedia'da lig maçı tarihi TFF'den ±1 gün farklı olan (ertelenen veya iptal edilen) 4 BJK lig maçı alınmadı:
26.11.2021, 07.08.2022, 28.08.2022, 19.04.2023. `--refresh` bunu kuralla yapar: tur alanı sayı olan (lig haftası) ve aynı
stadyumda ±1 gün içinde lig maçı olan satır atlanır.

**Kategoriler** (`events.csv` → `category`): `europe_or_cup` 113, `friendly` 25, `national` 8, `other_league` 13,
`marathon` 5.

**İstanbul Maratonu** (`stadium_id = CITY`): 08.11.2020, 07.11.2021, 06.11.2022, 05.11.2023, 03.11.2024, her biri
06:00-15:00 (köprü ve sahil yolu kapamaları, yaklaşık saatler). Kaynak:
[Wikipedia: Istanbul Marathon](https://en.wikipedia.org/wiki/Istanbul_Marathon).

**Bilinen eksikler:** Kasımpaşa'nın 2021-22 ve 2024-25 sezon sayfası yok (kupa maçları Türkiye Kupası sayfalarından geldi).
Konserler, mitingler ve diğer büyük etkinlikler listede yok. Bu raporda sınırlılık olarak yazılır.
