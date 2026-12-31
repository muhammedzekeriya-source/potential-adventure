# Ortak Ev Gider Paylaşım Sistemi

## Çalıştırma (Windows)
1. Python 3.10+ kurun ("Add Python to PATH" işaretli olsun).
2. Proje klasöründe: `pip install -r requirements.txt`
3. `python main.py`

`ev_gider.db` ilk açılışta otomatik oluşur; verileriniz bu dosyada kalır.

## Klasör yapısı
    OrtakEvGider/
      main.py          başlatıcı
      arayuz.py        ekranlar, pencereler, grafikler
      veritabani.py    SQLite ve veri doğrulama
      modeller.py      sınıflar ve hesaplama
      ui/ana.ui        Qt Designer ana pencere (menü ve sayfa alanı)
      test.py          hesaplama testleri (`python test.py`)
      requirements.txt

## Hesaplama mantığı (sunum için)
- Bakiye = ödediği giderler - kendi payı + yaptığı ödemeler - aldığı ödemeler.
- Bakiyeler saklanmaz, her seferinde kayıtlardan hesaplanır; böylece bir gider iki kez sayılmaz.
- Para kuruş olarak tam sayı tutulur. 100 TL / 3 = 33,34 + 33,33 + 33,33.
- Ödemeler netleştirilir: "kim kime" listesi, az sayıda transferle hesabı kapatır.
- Geçmişi olan kişi silinince pasife alınır; borcu veya alacağı varsa silinemez.
