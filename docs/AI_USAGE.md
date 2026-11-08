# AI Kullanım Kaydı

| Tarih | Kişi | Araç | Ne için kullanıldı | Neyi kullandık | Nasıl doğruladık |
|---|---|---|---|---|---|
| 07.11.2026 | Merve | Claude | Proje planı, hipotezler, repo iskeleti, geohash fonksiyonları | PROJE_REHBERI.md, src/geo_utils.py | Geohash çıktıları haritada kontrol edildi (YAPILACAK) |
| 07.11.2026 | Emre | ChatGPT (Codex) | TFF fikstür ve Open-Meteo hava verisi toplama | `src/collect_fixtures.py`, `src/collect_weather.py`, yerel `data/interim/matches.csv` ve `weather_hourly.csv` | Python 3.13 ile derleme ve veri kontrolleri; 10 maç TFF detay sayfalarıyla karşılaştırıldı; hava verisinde 5 stadyum için saat kapsamı ve eksik değerler kontrol edildi |
| 08.11.2026 | Emre | ChatGPT (Codex) | Güncel İBB verilerine uyum, ortak maç günü bayrağı, resmi tatil/arife ve genel COVID kısıtlamaları, kontrol günü eşleştirme | `collect_calendar.py`, `control_days.py`, toplayıcı güncellemeleri, kaynak notları ve altı otomatik kontrol | Altı unittest geçti; 4.335.900 İBB satırında anahtar/hız kontrolleri yapıldı; hava API yanıtında Europe/Istanbul ve UTC+3 doğrulandı; 425 maçın kontrol günü ve dışlama kayıtları üretildi. Kuralların kaynakları `docs/CALENDAR_SOURCES.md` dosyasında. |
