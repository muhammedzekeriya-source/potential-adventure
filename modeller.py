"""Veri sınıfları ve hesaplama mantığı. Para her yerde kuruş (tam sayı) tutulur."""
from dataclasses import dataclass, field


@dataclass
class EvArkadasi:
    id: int
    ad: str
    telefon: str = ""
    eposta: str = ""
    aktif: int = 1


@dataclass
class Gider:
    id: int
    aciklama: str
    tutar: int
    tarih: str                 # YYYY-AA-GG
    kategori_id: int
    odeyen_id: int
    paylar: dict = field(default_factory=dict)   # {kisi_id: kuruş}


@dataclass
class Odeme:
    id: int
    borclu_id: int
    alacakli_id: int
    tutar: int
    tarih: str


def tl(kurus):
    s = f"{kurus / 100:,.2f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".") + " TL"


def esit_bol(tutar, kisiler):
    """Artan kuruşlar ilk kişilere birer birer dağıtılır; toplam her zaman tutara eşittir."""
    taban, artan = divmod(tutar, len(kisiler))
    return {k: taban + (i < artan) for i, k in enumerate(kisiler)}


def bakiyeler(kisiler, giderler, odemeler):
    """Artı bakiye: alacaklı. Eksi bakiye: borçlu."""
    b = {k.id: 0 for k in kisiler}
    for g in giderler:
        b[g.odeyen_id] += g.tutar
        for k, pay in g.paylar.items():
            b[k] -= pay
    for o in odemeler:
        b[o.borclu_id] += o.tutar
        b[o.alacakli_id] -= o.tutar
    return b


def transferler(bakiye):
    """Net borçları az sayıda ödemeye indirger: [(borçlu, alacaklı, kuruş)]."""
    alacak = sorted(([v, k] for k, v in bakiye.items() if v > 0), reverse=True)
    borc = sorted(([-v, k] for k, v in bakiye.items() if v < 0), reverse=True)
    sonuc, i, j = [], 0, 0
    while i < len(borc) and j < len(alacak):
        m = min(borc[i][0], alacak[j][0])
        sonuc.append((borc[i][1], alacak[j][1], m))
        borc[i][0] -= m
        alacak[j][0] -= m
        i += borc[i][0] == 0
        j += alacak[j][0] == 0
    return sonuc
