from modeller import Gider, transferler
from veritabani import VeritabaniYoneticisi

db = VeritabaniYoneticisi(":memory:")
a, b, c = (db.kisi_kaydet(x) for x in ("Ali", "Ayşe", "Can"))
db.gider_kaydet(Gider(None, "Market", 90000, "2026-12-01", 1, a, {a: 30000, b: 30000, c: 30000}))
assert db.bakiyeler() == {a: 60000, b: -30000, c: -30000}
db.odeme_ekle(b, a, 30000)
assert transferler(db.bakiyeler()) == [(c, a, 30000)]
for hata in (lambda: db.odeme_ekle(b, a, 1), lambda: db.kisi_sil(c),
             lambda: db.gider_kaydet(Gider(None, "x", 100, "2026-12-01", 1, a, {a: 50}))):
    try:
        hata()
        raise AssertionError("hata bekleniyordu")
    except ValueError:
        pass
print("Tüm testler başarılı.")
