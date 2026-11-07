"""
Geohash yardımcı fonksiyonları (dış kütüphane gerektirmez).

Neden kendimiz yazdık?
- Bazı geohash kütüphaneleri (ör. python-geohash) Windows'ta kurulumda sorun çıkarıyor.
- Algoritma kısa ve anlaşılır; sunumda "geohash nasıl çalışır" sorusuna cevap verebilmek için
  kodu okumak da faydalı.

Geohash nasıl çalışır (kısaca):
- Enlem ve boylam aralığı tekrar tekrar ikiye bölünür. Her bölmede nokta sol/alt yarıdaysa 0,
  sağ/üst yarıdaysa 1 yazılır. Boylam ve enlem bitleri sırayla dizilir.
- Her 5 bit, 32 karakterlik bir alfabeden bir karaktere çevrilir.
- 6 karakter = 30 bit. Ekvatorda 1.2 km x 0.6 km; İstanbul enleminde (41°) yaklaşık 0.9 km (doğu-batı) x 0.6 km (kuzey-güney).
"""

from __future__ import annotations

_BASE32 = "0123456789bcdefghjkmnpqrstuvwxyz"
_DECODE_MAP = {c: i for i, c in enumerate(_BASE32)}


def encode(lat: float, lon: float, precision: int = 6) -> str:
    """Enlem/boylamı geohash koduna çevirir."""
    lat_rng, lon_rng = [-90.0, 90.0], [-180.0, 180.0]
    bits, bit_count, even, out = 0, 0, True, []
    while len(out) < precision:
        rng, val = (lon_rng, lon) if even else (lat_rng, lat)
        mid = (rng[0] + rng[1]) / 2
        if val >= mid:
            bits = (bits << 1) | 1
            rng[0] = mid
        else:
            bits = bits << 1
            rng[1] = mid
        even = not even
        bit_count += 1
        if bit_count == 5:
            out.append(_BASE32[bits])
            bits, bit_count = 0, 0
    return "".join(out)


def decode_bbox(gh: str) -> tuple[float, float, float, float]:
    """Geohash hücresinin sınırlarını döndürür: (lat_min, lat_max, lon_min, lon_max)."""
    lat_rng, lon_rng = [-90.0, 90.0], [-180.0, 180.0]
    even = True
    for ch in gh:
        val = _DECODE_MAP[ch]
        for shift in range(4, -1, -1):
            bit = (val >> shift) & 1
            rng = lon_rng if even else lat_rng
            mid = (rng[0] + rng[1]) / 2
            if bit:
                rng[0] = mid
            else:
                rng[1] = mid
            even = not even
    return lat_rng[0], lat_rng[1], lon_rng[0], lon_rng[1]


def decode(gh: str) -> tuple[float, float]:
    """Hücrenin merkez noktası (lat, lon)."""
    a, b, c, d = decode_bbox(gh)
    return (a + b) / 2, (c + d) / 2


def ring_cells(gh: str, k: int) -> dict[str, int]:
    """
    Merkez hücre etrafında k halkaya kadar tüm hücreleri döndürür.
    Sonuç: {geohash: halka_numarası}. 0 = stadyum hücresi, 1 = hemen komşular (8 hücre),
    2 = ikinci halka (16 hücre) ...

    Halka (ring) = Chebyshev mesafesi: hücreler satranç tahtasındaki şah hamlesi gibi sayılır.
    Bu, hocanın istediği "hücre/mahalle düzeyinde mesafe" tanımıdır; metre cinsinden kesin
    mesafe iddia etmez.
    """
    lat_min, lat_max, lon_min, lon_max = decode_bbox(gh)
    dlat, dlon = lat_max - lat_min, lon_max - lon_min
    clat, clon = decode(gh)
    result: dict[str, int] = {}
    for i in range(-k, k + 1):
        for j in range(-k, k + 1):
            cell = encode(clat + i * dlat, clon + j * dlon, len(gh))
            result[cell] = max(abs(i), abs(j))
    return result


if __name__ == "__main__":
    # Hızlı kontrol: Kadıköy'deki stadyum (koordinat yaklaşık, Google Maps ile doğrulayın)
    g = encode(40.9876, 29.0369)
    print("Ülker Stadyumu hücresi:", g, "sınırlar:", decode_bbox(g))
    print("2 halka içindeki hücre sayısı:", len(ring_cells(g, 2)))  # 25 olmalı
