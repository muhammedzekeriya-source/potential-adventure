import os
import sqlite3
from datetime import date

from modeller import EvArkadasi, Gider, Odeme, bakiyeler

SEMA = """
CREATE TABLE IF NOT EXISTS kisiler(id INTEGER PRIMARY KEY, ad TEXT NOT NULL,
  telefon TEXT, eposta TEXT, aktif INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS kategoriler(id INTEGER PRIMARY KEY, ad TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS giderler(id INTEGER PRIMARY KEY, aciklama TEXT NOT NULL,
  tutar INTEGER NOT NULL CHECK(tutar>0), tarih TEXT NOT NULL,
  kategori_id INTEGER NOT NULL REFERENCES kategoriler(id),
  odeyen_id INTEGER NOT NULL REFERENCES kisiler(id));
CREATE TABLE IF NOT EXISTS paylar(gider_id INTEGER REFERENCES giderler(id) ON DELETE CASCADE,
  kisi_id INTEGER REFERENCES kisiler(id), tutar INTEGER NOT NULL CHECK(tutar>=0),
  PRIMARY KEY(gider_id, kisi_id));
CREATE TABLE IF NOT EXISTS odemeler(id INTEGER PRIMARY KEY,
  borclu_id INTEGER REFERENCES kisiler(id), alacakli_id INTEGER REFERENCES kisiler(id),
  tutar INTEGER NOT NULL CHECK(tutar>0), tarih TEXT NOT NULL);
"""


class VeritabaniYoneticisi:
    def __init__(self, yol=None):
        yol = yol or os.path.join(os.path.dirname(os.path.abspath(__file__)), "ev_gider.db")
        self.db = sqlite3.connect(yol)
        self.db.execute("PRAGMA foreign_keys=ON")
        with self.db:
            self.db.executescript(SEMA)
            if not self.kategoriler():
                for ad in ("Kira", "Elektrik", "Su", "Doğalgaz", "İnternet", "Market", "Diğer"):
                    self.db.execute("INSERT INTO kategoriler(ad) VALUES(?)", (ad,))

    def _q(self, sql, p=()):
        return self.db.execute(sql, p).fetchall()

    # --- kişiler ve kategoriler
    def kisiler(self):
        return [EvArkadasi(*r) for r in self._q("SELECT * FROM kisiler ORDER BY ad")]

    def kisi_kaydet(self, ad, telefon="", eposta="", kid=None):
        ad = ad.strip()
        if not ad:
            raise ValueError("Ad boş bırakılamaz.")
        if any(k.aktif and k.id != kid and k.ad.casefold() == ad.casefold() for k in self.kisiler()):
            raise ValueError("Bu adda bir ev arkadaşı zaten var.")
        if eposta and ("@" not in eposta or "." not in eposta.split("@")[-1]):
            raise ValueError("E-posta adresi geçersiz.")
        if telefon and not telefon.replace(" ", "").lstrip("+").isdigit():
            raise ValueError("Telefon yalnızca rakam içermelidir.")
        with self.db:
            if kid:
                self.db.execute("UPDATE kisiler SET ad=?,telefon=?,eposta=? WHERE id=?",
                                (ad, telefon, eposta, kid))
                return kid
            return self.db.execute("INSERT INTO kisiler(ad,telefon,eposta) VALUES(?,?,?)",
                                   (ad, telefon, eposta)).lastrowid

    def kisi_sil(self, kid):
        """Geçmişi olan kişi hesaplar bozulmasın diye silinmez, pasife alınır."""
        if self.bakiyeler().get(kid, 0) != 0:
            raise ValueError("Borcu veya alacağı olan kişi silinemez. Önce hesabı kapatın.")
        gecmis = self._q("SELECT 1 FROM giderler WHERE odeyen_id=? UNION SELECT 1 FROM paylar "
                         "WHERE kisi_id=? UNION SELECT 1 FROM odemeler WHERE borclu_id=? "
                         "OR alacakli_id=?", (kid,) * 4)
        with self.db:
            self.db.execute("UPDATE kisiler SET aktif=0 WHERE id=?" if gecmis
                            else "DELETE FROM kisiler WHERE id=?", (kid,))

    def kategoriler(self):
        return dict(self._q("SELECT id, ad FROM kategoriler ORDER BY ad"))

    def kategori_ekle(self, ad):
        ad = ad.strip()
        if not ad or any(a.casefold() == ad.casefold() for a in self.kategoriler().values()):
            raise ValueError("Kategori adı boş veya zaten kayıtlı.")
        with self.db:
            return self.db.execute("INSERT INTO kategoriler(ad) VALUES(?)", (ad,)).lastrowid

    # --- giderler
    def giderler(self):
        liste = {r[0]: Gider(*r) for r in self._q("SELECT * FROM giderler ORDER BY tarih DESC, id DESC")}
        for gid, kid, tutar in self._q("SELECT * FROM paylar"):
            liste[gid].paylar[kid] = tutar
        return list(liste.values())

    def gider_kaydet(self, g):
        if not g.aciklama.strip():
            raise ValueError("Açıklama boş bırakılamaz.")
        if g.tutar <= 0:
            raise ValueError("Tutar sıfırdan büyük olmalıdır.")
        if not g.paylar:
            raise ValueError("En az bir kişi seçin.")
        if min(g.paylar.values()) < 0 or sum(g.paylar.values()) != g.tutar:
            raise ValueError("Payların toplamı gider tutarına eşit olmalıdır.")
        v = (g.aciklama.strip(), g.tutar, g.tarih, g.kategori_id, g.odeyen_id)
        with self.db:      # gider ve payları tek işlemde yazılır
            if g.id:
                self.db.execute("UPDATE giderler SET aciklama=?,tutar=?,tarih=?,kategori_id=?,"
                                "odeyen_id=? WHERE id=?", v + (g.id,))
                self.db.execute("DELETE FROM paylar WHERE gider_id=?", (g.id,))
                gid = g.id
            else:
                gid = self.db.execute("INSERT INTO giderler(aciklama,tutar,tarih,kategori_id,"
                                      "odeyen_id) VALUES(?,?,?,?,?)", v).lastrowid
            self.db.executemany("INSERT INTO paylar VALUES(?,?,?)",
                                [(gid, k, t) for k, t in g.paylar.items()])
        return gid

    def gider_sil(self, gid):
        with self.db:
            self.db.execute("DELETE FROM giderler WHERE id=?", (gid,))

    # --- ödemeler
    def odemeler(self):
        return [Odeme(*r) for r in self._q("SELECT * FROM odemeler ORDER BY id DESC")]

    def bakiyeler(self):
        return bakiyeler(self.kisiler(), self.giderler(), self.odemeler())

    def odeme_ekle(self, borclu, alacakli, tutar):
        b = self.bakiyeler()
        if borclu == alacakli or not 0 < tutar <= min(-b[borclu], b[alacakli]):
            raise ValueError("Ödeme tutarı mevcut borçtan büyük olamaz ve sıfırdan büyük olmalıdır.")
        with self.db:
            self.db.execute("INSERT INTO odemeler(borclu_id,alacakli_id,tutar,tarih) VALUES(?,?,?,?)",
                            (borclu, alacakli, tutar, date.today().isoformat()))

    def odeme_sil(self, oid):
        with self.db:
            self.db.execute("DELETE FROM odemeler WHERE id=?", (oid,))
