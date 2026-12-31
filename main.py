import sys

from PyQt5.QtWidgets import QApplication

from arayuz import AnaPencere
from veritabani import VeritabaniYoneticisi

if __name__ == "__main__":
    uygulama = QApplication(sys.argv)
    pencere = AnaPencere(VeritabaniYoneticisi())
    pencere.show()
    sys.exit(uygulama.exec_())
