"""Stadyum koordinatları için kontroller.

Neden? 27.11.2026'da Beşiktaş stadyumunun boylamının yanlış girildiği fark edildi (29.0073 yerine 28.9942):
nokta stadyumun ~1,1 km doğusuna, içinde yol olmayan bir hücreye düşüyordu. Bu testler aynı hatanın
tekrar olmasını ve koordinatların dosyalar arasında farklılaşmasını engeller.

Çalıştırma (proje kökünden):  python -m unittest discover -s tests -v
"""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from collect_ibb import STADIUMS  # noqa: E402
from geo_utils import encode  # noqa: E402

# Bağımsız kaynak: Wikidata P625 (27.11.2026'da okundu). Beşiktaş için OpenStreetMap stadyum alanının
# ağırlık merkezi (41.03942, 28.99449) bu noktaya 25 m uzakta.
REFERENCE = {
    "FB": (40.98778, 29.03694),    # Şükrü Saracoğlu Stadium
    "BJK": (41.03917, 28.99417),   # Beşiktaş Stadium (Q14914703)
    "GS": (41.10278, 28.99056),    # Rams Park
    "IBFK": (41.12278, 28.80861),  # Başakşehir Fatih Terim Stadium
    "KAS": (41.03278, 28.97250),   # Recep Tayyip Erdoğan Stadium
}


def km(a, b):
    """İki (enlem, boylam) noktası arası büyük daire mesafesi (km)."""
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def module_constant(path: str, name: str) -> dict:
    """Bir dosyadaki sözlük sabitini, dosyayı çalıştırmadan okur (ağır import'lardan kaçınmak için)."""
    import ast
    tree = ast.parse((Path(__file__).resolve().parents[1] / path).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise KeyError(f"{name} {path} içinde yok")


class TestStadiumCoordinates(unittest.TestCase):
    def test_close_to_reference(self):
        for sid, ref in REFERENCE.items():
            self.assertLess(km(STADIUMS[sid], ref), 0.3, f"{sid} referans konumdan 300 m'den uzak")

    def test_besiktas_cell(self):
        # Stadyum alanı sxk97y/sxk97z sınırında; merkez sxk97y'de (verinin ~%95'i var).
        # Eski yanlış hücre sxk9kn'de hiç veri yoktu.
        self.assertEqual(encode(*STADIUMS["BJK"], 6), "sxk97y")

    def test_same_coordinates_in_all_files(self):
        for path, name in [("src/collect_weather.py", "STADIUMS"), ("src/model_extensions.py", "STADIUM_XY"),
                           ("src/make_dashboard.py", "STADIUM_XY"), ("src/report_extensions.py", "STADIUM_XY")]:
            other = module_constant(path, name)
            for sid, xy in STADIUMS.items():
                self.assertAlmostEqual(other[sid][0], xy[0], places=4, msg=f"{path} {sid} enlem")
                self.assertAlmostEqual(other[sid][1], xy[1], places=4, msg=f"{path} {sid} boylam")


if __name__ == "__main__":
    unittest.main()
