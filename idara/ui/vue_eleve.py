"""عناصر الصفحة الجامعة للتلميذ (توجيه المدير 2026-11-29): بطاقات بيضاء بحواف ناعمة، أيقونة في مربع ملون خافت،
شارة عدد، وحالة فارغة بإطار متقطع، وصورة رمزية بالحروف الأولى، وتبويبات مقطعية. المظهر مأخوذ من نموذج المدير
والمحتوى من البرنامج نفسه."""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from idara.ui import pictos

INDIGO = "#4F46E5"
ENCRE = "#0F172A"
GRIS = "#64748B"
BORD = "#E5E7EB"

STYLE = f"""
QWidget#vueEleve {{ background: #F4F6FB; }}
QFrame#carteVue {{ background: #FFFFFF; border: 1px solid {BORD}; border-radius: 16px; }}
QFrame#barreActions {{ background: #FFFFFF; border: 1px solid {BORD}; border-radius: 16px; }}
QFrame#ligneProfs {{ background: #FFFFFF; border: 1px solid {BORD}; border-radius: 14px; }}
QLabel#nomVue {{ font-size: 17pt; font-weight: 800; color: {ENCRE}; background: transparent; }}
QLabel#niveauVue {{ font-size: 11pt; color: #334155; background: transparent; }}
QLabel#puceVue {{ background: #F1F5F9; border: 1px solid #E2E8F0; border-radius: 8px; padding: 5px 10px;
                  color: #334155; }}
QLabel#titreSection {{ font-size: 12.5pt; font-weight: 800; color: {ENCRE}; background: transparent; }}
QLabel#sousSection {{ color: {GRIS}; background: transparent; }}
QLabel#titreVide {{ font-weight: 800; color: #1E293B; background: transparent; }}
QLabel#sousVide {{ color: #94A3B8; background: transparent; }}
QFrame#videVue {{ background: #F8FAFC; border: 1.5px dashed #CBD5E1; border-radius: 12px; }}
QLabel#texteProfs {{ color: #334155; background: transparent; }}
QPushButton#ongletVue {{ background: transparent; border: none; border-radius: 10px; padding: 10px 26px;
                         font-weight: 700; color: #334155; }}
QPushButton#ongletVue:hover {{ background: #E2E8F0; }}
QPushButton#ongletVue:checked {{ background: {INDIGO}; color: white; }}
QFrame#barreOnglets {{ background: #F1F5F9; border: 1px solid #E2E8F0; border-radius: 12px; }}
QLabel#ligneInfo {{ background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 10px; padding: 8px 12px;
                    color: #1E293B; }}
QLabel#alerteImportante {{ background: #FFF7ED; border: 1px solid #FED7AA; border-radius: 10px; padding: 8px 12px;
                           color: #9A3412; }}
QLabel#alerteInfo {{ background: #EFF6FF; border: 1px solid #BFDBFE; border-radius: 10px; padding: 8px 12px;
                     color: #1E3A8A; }}
QLabel#titreActions {{ font-size: 12.5pt; font-weight: 800; color: {ENCRE}; background: transparent; }}
"""


class Avatar(QWidget):
    """صورة رمزية: الحرفان الأولان على تدرج لوني (أزرق للذكور ووردي للإناث) داخل إطار بلون المؤشر."""

    def __init__(self, taille: int = 84, parent=None):
        super().__init__(parent)
        self.texte, self.sexe = "", "M"
        self.setFixedSize(taille, taille)

    def definir(self, texte: str, sexe: str) -> None:
        self.texte, self.sexe = texte, sexe
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(3, 3, self.width() - 6, self.height() - 6)
        g = QLinearGradient(r.topRight(), r.bottomLeft())
        a, b = ("#F472B6", "#BE185D") if self.sexe == "F" else ("#60A5FA", "#1D4ED8")
        g.setColorAt(0, QColor(a))
        g.setColorAt(1, QColor(b))
        p.setPen(QPen(QColor(INDIGO), 3))
        p.setBrush(g)
        p.drawRoundedRect(r, 16, 16)
        f = QFont(self.font())
        f.setPixelSize(int(self.height() * 0.36))
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("white"))
        p.drawText(r, Qt.AlignCenter, self.texte)
        p.end()


def pastille_carree(picto: str, couleur: str, taille: int = 44) -> QLabel:
    """الأيقونة في مربع بحواف مستديرة ولون خافت، كما في نموذج المدير."""
    lab = QLabel()
    lab.setFixedSize(taille, taille)
    lab.setAlignment(Qt.AlignCenter)
    c = QColor(couleur)
    lab.setStyleSheet(f"background: rgba({c.red()},{c.green()},{c.blue()},38); border-radius: 12px;")
    lab.setPixmap(pictos.pixmap(picto, couleur, int(taille * 0.5), 2.1))
    return lab


def badge(texte: str, couleur: str) -> QLabel:
    lab = QLabel(texte)
    c = QColor(couleur)
    lab.setStyleSheet(f"background: rgba({c.red()},{c.green()},{c.blue()},22); color: {couleur}; "
                      f"border: 1px solid rgba({c.red()},{c.green()},{c.blue()},90); border-radius: 13px; "
                      f"padding: 3px 12px; font-weight: 700;")
    return lab


class CarteSection(QFrame):
    """بطاقة قسم: الأيقونة ثم العنوان والوصف، وشارة أو زر في الطرف الآخر، ثم المحتوى تحت خط فاصل."""

    def __init__(self, titre: str, sous: str, picto: str, couleur: str, parent=None):
        super().__init__(parent)
        self.setObjectName("carteVue")
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        tete = QWidget()
        h = QHBoxLayout(tete)
        h.setContentsMargins(22, 18, 22, 16)
        h.setSpacing(12)
        h.addWidget(pastille_carree(picto, couleur))
        tv = QVBoxLayout()
        tv.setSpacing(2)
        t = QLabel(titre)
        t.setObjectName("titreSection")
        s = QLabel(sous)
        s.setObjectName("sousSection")
        s.setWordWrap(True)
        tv.addWidget(t)
        tv.addWidget(s)
        h.addLayout(tv, 1)
        self.zone_droite = QHBoxLayout()
        h.addLayout(self.zone_droite)
        v.addWidget(tete)
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet("background: #EEF0F4; border: none;")
        v.addWidget(sep)
        self.corps = QVBoxLayout()
        self.corps.setContentsMargins(22, 16, 22, 18)
        self.corps.setSpacing(8)
        v.addLayout(self.corps, 1)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)

    def ajouter_droite(self, w: QWidget) -> None:
        self.zone_droite.addWidget(w)


def etat_vide(picto: str, titre: str, sous: str) -> QFrame:
    """حالة فارغة: أيقونة في دائرة، عنوان، وسطر توضيحي داخل إطار متقطع."""
    f = QFrame()
    f.setObjectName("videVue")
    v = QVBoxLayout(f)
    v.setContentsMargins(16, 22, 16, 22)
    v.setSpacing(6)
    ic = QLabel()
    ic.setAlignment(Qt.AlignCenter)
    ic.setPixmap(pictos.pastille(picto, "#64748B", 46))
    ic.setStyleSheet("background: transparent;")
    v.addWidget(ic)
    t = QLabel(titre)
    t.setObjectName("titreVide")
    t.setAlignment(Qt.AlignCenter)
    v.addWidget(t)
    s = QLabel(sous)
    s.setObjectName("sousVide")
    s.setAlignment(Qt.AlignCenter)
    s.setWordWrap(True)
    v.addWidget(s)
    f.titre, f.sous = t, s
    return f


def onglet(texte: str, picto: str) -> QPushButton:
    b = QPushButton(texte)
    b.setObjectName("ongletVue")
    b.setCheckable(True)
    b.setCursor(Qt.PointingHandCursor)
    b.setIcon(pictos.icone(picto, "#475569", 18))
    b.setIconSize(QSize(18, 18))
    b.toggled.connect(lambda on, bb=b, pc=picto: bb.setIcon(pictos.icone(pc, "#FFFFFF" if on else "#475569", 18)))
    return b


def vider(lay) -> None:
    while lay.count():
        it = lay.takeAt(0)
        if it.widget():
            it.widget().deleteLater()
        elif it.layout():
            vider(it.layout())
