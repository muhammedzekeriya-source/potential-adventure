import os
from datetime import date

from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PyQt5 import uic
from PyQt5.QtCore import QDate, Qt
from PyQt5.QtWidgets import *

from modeller import Gider, esit_bol, tl, transferler

STIL = """
*{font-family:'Segoe UI';font-size:10pt;color:#1e293b}
QMainWindow,QDialog,#sayfalar>QWidget{background:#f1f5f9}
#yanMenu{background:#1e293b}
#logo{color:white;font-size:14pt;font-weight:bold;padding:14px 6px}
#menu{background:transparent;border:0;outline:0}
#menu::item{color:#cbd5e1;padding:12px;border-radius:8px}
#menu::item:selected{background:#4f46e5;color:white}
#baslik{font-size:18pt;font-weight:bold}
#kart{background:white;border:1px solid #e2e8f0;border-radius:10px}
#deger{font-size:18pt;font-weight:bold;color:#4f46e5}
QPushButton{background:#4f46e5;color:white;border:0;border-radius:6px;padding:8px 16px}
QPushButton:hover{background:#4338ca}
QPushButton#sil{background:#dc2626}
QTableWidget{background:white;border:1px solid #e2e8f0;border-radius:8px;alternate-background-color:#f8fafc}
QTableWidget::item:selected{background:#e0e7ff;color:#1e293b}
QHeaderView::section{background:#e2e8f0;border:0;padding:8px;font-weight:bold}
QLineEdit,QComboBox,QDateEdit,QDoubleSpinBox{background:white;border:1px solid #cbd5e1;border-radius:6px;padding:6px}
"""


def tarih_tr(iso):
    return QDate.fromString(iso, "yyyy-MM-dd").toString("dd.MM.yyyy")


def tablo(basliklar):
    t = QTableWidget(0, len(basliklar))
    t.setHorizontalHeaderLabels(basliklar)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    t.verticalHeader().hide()
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setAlternatingRowColors(True)
    return t


def doldur(t, satirlar):
    """satirlar: [(kayıt_kimliği, [hücreler])]"""
    t.clearSelection()
    t.setCurrentCell(-1, -1)
    t.setRowCount(len(satirlar))
    for i, (kimlik, hucreler) in enumerate(satirlar):
        for j, h in enumerate(hucreler):
            it = QTableWidgetItem(str(h))
            it.setData(Qt.UserRole, kimlik)
            t.setItem(i, j, it)


def secili(t):
    s = t.selectedItems()
    return s[0].data(Qt.UserRole) if s else None


def dugme(metin, islev, sil=False):
    b = QPushButton(metin)
    if sil:
        b.setObjectName("sil")
    b.clicked.connect(lambda _: islev())
    return b


def satir(*ogeler):
    h = QHBoxLayout()
    for o in ogeler:
        h.addWidget(o)
    h.addStretch()
    return h


class Pencere(QDialog):
    """Ortak ekleme/düzenleme penceresi. Kayıt hatasında açık kalır."""
    def __init__(self, ust, baslik, kaydet):
        super().__init__(ust)
        self.setWindowTitle(baslik)
        self.setMinimumWidth(440)
        self.kaydet = kaydet
        self.form = QFormLayout(self)
        self.kutu = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        self.kutu.button(QDialogButtonBox.Save).setText("Kaydet")
        self.kutu.button(QDialogButtonBox.Cancel).setText("Vazgeç")
        self.kutu.accepted.connect(self.accept)
        self.kutu.rejected.connect(self.reject)

    def accept(self):
        try:
            self.kaydet()
        except ValueError as e:
            QMessageBox.warning(self, "Hatalı giriş", str(e))
            return
        super().accept()


class GiderPenceresi(Pencere):
    def __init__(self, ust, db, gider=None):
        super().__init__(ust, "Gideri düzenle" if gider else "Yeni gider", self._kaydet)
        self.db, self.gider = db, gider
        eski = gider.paylar if gider else {}
        kisiler = [k for k in db.kisiler()
                   if k.aktif or k.id in eski or (gider and k.id == gider.odeyen_id)]
        self.aciklama = QLineEdit(gider.aciklama if gider else "")
        self.tutar = self._para(gider.tutar if gider else 0)
        self.tarih = QDateEdit(QDate.fromString(gider.tarih, "yyyy-MM-dd") if gider
                               else QDate.currentDate())
        self.tarih.setCalendarPopup(True)
        self.tarih.setDisplayFormat("dd.MM.yyyy")
        self.kategori, self.odeyen = QComboBox(), QComboBox()
        for i, ad in db.kategoriler().items():
            self.kategori.addItem(ad, i)
        for k in kisiler:
            self.odeyen.addItem(k.ad, k.id)
        if gider:
            self.kategori.setCurrentIndex(self.kategori.findData(gider.kategori_id))
            self.odeyen.setCurrentIndex(self.odeyen.findData(gider.odeyen_id))
        self.tur = QComboBox()
        self.tur.addItems(["Eşit paylaş", "Özel tutarlar"])
        for ad, w in (("Açıklama", self.aciklama), ("Tutar", self.tutar), ("Tarih", self.tarih),
                      ("Kategori", self.kategori), ("Ödeyen", self.odeyen), ("Paylaşım", self.tur)):
            self.form.addRow(ad, w)
        self.kisiler = {}
        for k in kisiler:
            c, p = QCheckBox(k.ad), self._para(eski.get(k.id, 0))
            c.setChecked(k.id in eski if gider else True)
            c.toggled.connect(self.onizle)
            self.form.addRow(c, p)
            self.kisiler[k.id] = (c, p)
        if gider and eski != esit_bol(gider.tutar, sorted(eski)):
            self.tur.setCurrentIndex(1)
        self.tur.currentIndexChanged.connect(self.onizle)
        self.tutar.valueChanged.connect(self.onizle)
        self.form.addRow(self.kutu)
        self.onizle()

    def _para(self, kurus):
        s = QDoubleSpinBox()
        s.setRange(0, 10_000_000)
        s.setSuffix(" TL")
        s.setValue(kurus / 100)
        return s

    def secilenler(self):
        return sorted(k for k, (c, _) in self.kisiler.items() if c.isChecked())

    def onizle(self):
        esit, secim = self.tur.currentIndex() == 0, self.secilenler()
        paylar = esit_bol(round(self.tutar.value() * 100), secim) if secim else {}
        for k, (c, p) in self.kisiler.items():
            p.setEnabled(not esit and c.isChecked())
            if esit or not c.isChecked():
                p.setValue(paylar.get(k, 0) / 100)

    def _kaydet(self):
        tutar = round(self.tutar.value() * 100)
        secim = self.secilenler()
        if self.tur.currentIndex() == 0 and secim:
            paylar = esit_bol(tutar, secim)
        else:
            paylar = {k: round(self.kisiler[k][1].value() * 100) for k in secim}
        self.db.gider_kaydet(Gider(self.gider.id if self.gider else None, self.aciklama.text(),
                                   tutar, self.tarih.date().toString("yyyy-MM-dd"),
                                   self.kategori.currentData(), self.odeyen.currentData(), paylar))


class AnaPencere(QMainWindow):
    def __init__(self, db):
        super().__init__()
        uic.loadUi(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui", "ana.ui"), self)
        self.db = db
        self.setStyleSheet(STIL)
        for ad, kur in (("Ana Sayfa", self.ana_sayfa), ("Ev Arkadaşları", self.kisi_sayfasi),
                        ("Gider Yönetimi", self.gider_sayfasi),
                        ("Borç ve Alacaklar", self.borc_sayfasi), ("Raporlama", self.rapor_sayfasi)):
            self.menu.addItem(ad)
            sayfa = QWidget()
            d = QVBoxLayout(sayfa)
            d.setContentsMargins(24, 20, 24, 20)
            d.setSpacing(12)
            baslik = QLabel(ad)
            baslik.setObjectName("baslik")
            d.addWidget(baslik)
            kur(d)
            self.sayfalar.addWidget(sayfa)
        self.menu.currentRowChanged.connect(self.sayfalar.setCurrentIndex)
        self.menu.setCurrentRow(0)
        self.yenile()

    # --- sayfaların kurulumu
    def ana_sayfa(self, d):
        h = QHBoxLayout()
        self.kartlar = []
        for ad in ("Toplam gider", "Bu ayki harcama", "Kişi sayısı", "Bekleyen borç"):
            kart = QFrame()
            kart.setObjectName("kart")
            v = QVBoxLayout(kart)
            deger = QLabel()
            deger.setObjectName("deger")
            v.addWidget(QLabel(ad))
            v.addWidget(deger)
            h.addWidget(kart)
            self.kartlar.append(deger)
        d.addLayout(h)
        d.addWidget(QLabel("Son giderler"))
        self.son = tablo(["Tarih", "Açıklama", "Ödeyen", "Tutar"])
        d.addWidget(self.son)

    def kisi_sayfasi(self, d):
        d.addLayout(satir(dugme("Kişi ekle", self.kisi_formu),
                          dugme("Düzenle", lambda: self.kisi_formu(True)),
                          dugme("Sil", self.kisi_sil, True)))
        self.kisi_t = tablo(["Ad", "Telefon", "E-posta", "Toplam ödediği", "Borcu", "Alacağı"])
        d.addWidget(self.kisi_t)

    def gider_sayfasi(self, d):
        d.addLayout(satir(dugme("Gider ekle", self.gider_formu),
                          dugme("Düzenle", lambda: self.gider_formu(True)),
                          dugme("Sil", self.gider_sil, True),
                          dugme("Kategori ekle", self.kategori_ekle)))
        self.ara = QLineEdit()
        self.ara.setPlaceholderText("Açıklamada ara")
        self.f_kat = QComboBox()
        self.bas, self.bit = QDateEdit(QDate(2020, 1, 1)), QDateEdit(QDate(2099, 12, 31))
        for t in (self.bas, self.bit):
            t.setCalendarPopup(True)
            t.setDisplayFormat("dd.MM.yyyy")
            t.dateChanged.connect(self.filtrele)
        self.ara.textChanged.connect(self.filtrele)
        self.f_kat.currentIndexChanged.connect(self.filtrele)
        d.addLayout(satir(self.ara, self.f_kat, QLabel("Başlangıç"), self.bas,
                          QLabel("Bitiş"), self.bit))
        self.gider_t = tablo(["Tarih", "Açıklama", "Kategori", "Ödeyen", "Tutar", "Paylaşım"])
        d.addWidget(self.gider_t)
        self.toplam = QLabel()
        d.addWidget(self.toplam)

    def borc_sayfasi(self, d):
        d.addWidget(QLabel("Yapılması gereken ödemeler"))
        self.borc_t = tablo(["Borçlu", "Alacaklı", "Tutar"])
        d.addWidget(self.borc_t)
        d.addLayout(satir(dugme("Ödendi olarak işaretle", self.odendi)))
        d.addWidget(QLabel("Ödeme geçmişi"))
        self.odeme_t = tablo(["Tarih", "Ödeyen", "Alan", "Tutar"])
        d.addWidget(self.odeme_t)
        d.addLayout(satir(dugme("Ödemeyi geri al", self.odeme_geri, True)))

    def rapor_sayfasi(self, d):
        self.sekil = Figure(facecolor="#f1f5f9")
        self.tuval = FigureCanvasQTAgg(self.sekil)
        d.addWidget(self.tuval)

    # --- işlemler
    def onay(self, soru):
        return QMessageBox.question(self, "Onay", soru) == QMessageBox.Yes

    def uyar(self, metin):
        QMessageBox.warning(self, "Uyarı", metin)

    def kisi_formu(self, duzenle=False):
        kid = secili(self.kisi_t) if duzenle else None
        if duzenle and not kid:
            return self.uyar("Önce listeden bir kişi seçin.")
        k = next((k for k in self.db.kisiler() if k.id == kid), None)
        alan = [QLineEdit(x) for x in ((k.ad, k.telefon, k.eposta) if k else ("", "", ""))]
        p = Pencere(self, "Kişiyi düzenle" if k else "Yeni ev arkadaşı",
                    lambda: self.db.kisi_kaydet(*[a.text().strip() for a in alan], kid=kid))
        for ad, a in zip(("Ad soyad", "Telefon", "E-posta"), alan):
            p.form.addRow(ad, a)
        p.form.addRow(p.kutu)
        if p.exec_():
            self.yenile()

    def kisi_sil(self):
        kid = secili(self.kisi_t)
        if not kid:
            return self.uyar("Önce listeden bir kişi seçin.")
        if self.onay("Seçili kişi silinsin mi?"):
            try:
                self.db.kisi_sil(kid)
            except ValueError as e:
                self.uyar(str(e))
            self.yenile()

    def gider_formu(self, duzenle=False):
        g = None
        if duzenle:
            g = next((g for g in self.db.giderler() if g.id == secili(self.gider_t)), None)
            if not g:
                return self.uyar("Önce listeden bir gider seçin.")
        elif not any(k.aktif for k in self.db.kisiler()):
            return self.uyar("Önce ev arkadaşı ekleyin.")
        if GiderPenceresi(self, self.db, g).exec_():
            self.yenile()

    def gider_sil(self):
        gid = secili(self.gider_t)
        if not gid:
            return self.uyar("Önce listeden bir gider seçin.")
        if self.onay("Gider silinsin mi? Borçlar yeniden hesaplanır."):
            self.db.gider_sil(gid)
            self.yenile()

    def kategori_ekle(self):
        ad, tamam = QInputDialog.getText(self, "Yeni kategori", "Kategori adı:")
        if tamam:
            try:
                self.db.kategori_ekle(ad)
            except ValueError as e:
                self.uyar(str(e))
            self.yenile()

    def odendi(self):
        t = secili(self.borc_t)
        if not t:
            return self.uyar("Önce bir borç seçin.")
        tutar, tamam = QInputDialog.getDouble(self, "Ödeme", "Ödenen tutar (TL):",
                                              t[2] / 100, 0.01, t[2] / 100, 2)
        if tamam:
            self.db.odeme_ekle(t[0], t[1], round(tutar * 100))
            self.yenile()

    def odeme_geri(self):
        oid = secili(self.odeme_t)
        if not oid:
            return self.uyar("Önce geçmişten bir ödeme seçin.")
        if self.onay("Ödeme kaydı geri alınsın mı?"):
            self.db.odeme_sil(oid)
            self.yenile()

    # --- ekranları güncelleme
    def yenile(self):
        kisiler, giderler = self.db.kisiler(), self.db.giderler()
        ad = {k.id: k.ad for k in kisiler}
        b = self.db.bakiyeler()
        ay = date.today().isoformat()[:7]
        for etiket, deger in zip(self.kartlar, (
                tl(sum(g.tutar for g in giderler)),
                tl(sum(g.tutar for g in giderler if g.tarih.startswith(ay))),
                sum(k.aktif for k in kisiler), tl(sum(v for v in b.values() if v > 0)))):
            etiket.setText(str(deger))
        doldur(self.son, [(g.id, [tarih_tr(g.tarih), g.aciklama, ad[g.odeyen_id], tl(g.tutar)])
                          for g in giderler[:8]])
        doldur(self.kisi_t, [(k.id, [k.ad, k.telefon, k.eposta,
                                     tl(sum(g.tutar for g in giderler if g.odeyen_id == k.id)),
                                     tl(max(-b[k.id], 0)), tl(max(b[k.id], 0))])
                             for k in kisiler if k.aktif or b[k.id]])
        secim = self.f_kat.currentData()
        self.f_kat.blockSignals(True)
        self.f_kat.clear()
        self.f_kat.addItem("Tüm kategoriler", None)
        for i, a in self.db.kategoriler().items():
            self.f_kat.addItem(a, i)
        self.f_kat.setCurrentIndex(max(self.f_kat.findData(secim), 0))
        self.f_kat.blockSignals(False)
        self.filtrele()
        doldur(self.borc_t, [((x, y, t), [ad[x], ad[y], tl(t)]) for x, y, t in transferler(b)])
        doldur(self.odeme_t, [(o.id, [tarih_tr(o.tarih), ad[o.borclu_id], ad[o.alacakli_id],
                                      tl(o.tutar)]) for o in self.db.odemeler()])
        self.grafik(kisiler, giderler)

    def filtrele(self):
        ad = {k.id: k.ad for k in self.db.kisiler()}
        kat = self.db.kategoriler()
        bas, bit = (t.date().toString("yyyy-MM-dd") for t in (self.bas, self.bit))
        ara, secim = self.ara.text().casefold(), self.f_kat.currentData()
        liste = [g for g in self.db.giderler()
                 if bas <= g.tarih <= bit and ara in g.aciklama.casefold()
                 and secim in (None, g.kategori_id)]
        doldur(self.gider_t, [(g.id, [
            tarih_tr(g.tarih), g.aciklama, kat[g.kategori_id], ad[g.odeyen_id], tl(g.tutar),
            ", ".join(f"{ad[k]}: {tl(v)}" for k, v in g.paylar.items())]) for g in liste])
        for i, g in enumerate(liste):
            self.gider_t.item(i, 5).setToolTip(self.gider_t.item(i, 5).text())
        self.toplam.setText(f"{len(liste)} gider, toplam {tl(sum(g.tutar for g in liste))}")

    def grafik(self, kisiler, giderler):
        self.sekil.clear()
        if not giderler:
            self.sekil.text(.5, .5, "Grafik için önce gider ekleyin.", ha="center")
            return self.tuval.draw()
        aylik, kategori = {}, {}
        adlar = self.db.kategoriler()
        for g in giderler:
            aylik[g.tarih[:7]] = aylik.get(g.tarih[:7], 0) + g.tutar / 100
            kategori[adlar[g.kategori_id]] = kategori.get(adlar[g.kategori_id], 0) + g.tutar / 100
        izgara = self.sekil.add_gridspec(2, 2)
        a = self.sekil.add_subplot(izgara[0, :])
        aylar = sorted(aylik)[-12:]
        cubuk = a.bar(aylar, [aylik[m] for m in aylar], color="#4f46e5", width=.5)
        a.bar_label(cubuk, fmt="%.0f TL")
        a.margins(y=.2)
        a.set_title("Aylık toplam gider")
        a = self.sekil.add_subplot(izgara[1, 0])
        a.pie(kategori.values(), labels=kategori.keys(), autopct="%1.0f%%")
        a.set_title("Kategorilere göre")
        a = self.sekil.add_subplot(izgara[1, 1])
        x = range(len(kisiler))
        a.bar([i - .2 for i in x], [sum(g.tutar for g in giderler if g.odeyen_id == k.id) / 100
                                    for k in kisiler], .4, label="Ödediği", color="#4f46e5")
        a.bar([i + .2 for i in x], [sum(g.paylar.get(k.id, 0) for g in giderler) / 100
                                    for k in kisiler], .4, label="Kendi payı", color="#14b8a6")
        a.set_xticks(list(x), [k.ad.split()[0] for k in kisiler])
        a.set_title("Kişi bazında")
        a.legend()
        self.sekil.tight_layout()
        self.tuval.draw()
