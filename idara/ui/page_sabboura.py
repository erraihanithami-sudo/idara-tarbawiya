"""صفحة «السبورة المرجعية» (القيادة والتدبير؛ نماذج المدير 2026-11-13): اثنتا عشرة لوحة تُملأ من البرنامج وتُعدَّل،
وتُولَّد على شكل النموذج: ترويسة المؤسسة، شريط العنوان البرتقالي، وجدول برأس أزرق."""

from __future__ import annotations

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath, QPolygonF
from PySide6.QtWidgets import (QAbstractItemView, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPushButton, QTableWidgetItem, QVBoxLayout, QWidget)

from idara.services import bureautique
from idara.services import sabboura as sb
from idara.ui import theme
from idara.ui.composants import bouton, carte
from idara.ui.formulaires import etiquette
from idara.ui.page_pedagogie import _page
from idara.ui.saisie import TableauRapide, message


def ruban_png(titre: str, largeur: int = 1300, hauteur: int = 230) -> bytes:
    """شريط العنوان كما في النموذج: شريط برتقالي مستدير، وعلى يمينه دائرة بيضاء فيها نجمة زليج، والعنوان بخط عريض."""
    img = QImage(largeur, hauteur, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    marge = 14
    bande = QRectF(marge, hauteur * 0.22, largeur - 2 * marge - hauteur * 0.35, hauteur * 0.62)
    ombre = QPainterPath()
    ombre.addRoundedRect(bande.translated(6, 8), bande.height() / 2, bande.height() / 2)
    p.fillPath(ombre, QColor(0, 0, 0, 45))
    g = QLinearGradient(bande.topLeft(), bande.bottomLeft())
    g.setColorAt(0, QColor("#FFC24D"))
    g.setColorAt(1, QColor("#F08A00"))
    chemin = QPainterPath()
    chemin.addRoundedRect(bande, bande.height() / 2, bande.height() / 2)
    p.fillPath(chemin, g)
    # الدائرة على اليمين (جهة البداية في العربية)
    r = hauteur * 0.46
    centre = QPointF(largeur - marge - r, hauteur / 2)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("white"))
    p.drawEllipse(centre, r, r)
    p.setBrush(QColor("#F08A00"))
    p.drawEllipse(centre, r * 0.86, r * 0.86)
    p.setBrush(QColor("white"))
    p.drawEllipse(centre, r * 0.78, r * 0.78)
    # نجمة زليج داخل الدائرة: الوثائق المولّدة لا تحمل أيقونة البرنامج (توجيهات المدير 2026-11-15)
    import math
    etoile = [QPointF(centre.x() + (r * 0.5 if k % 2 == 0 else r * 0.38) * math.cos(math.pi / 8 + k * math.pi / 8),
                      centre.y() + (r * 0.5 if k % 2 == 0 else r * 0.38) * math.sin(math.pi / 8 + k * math.pi / 8))
              for k in range(16)]
    p.setBrush(QColor("#F08A00"))
    p.drawPolygon(QPolygonF(etoile))
    p.setBrush(QColor("white"))
    p.drawEllipse(centre, r * 0.14, r * 0.14)
    # العنوان
    f = QFont(theme.police_titres() or "Arial")
    f.setPixelSize(int(bande.height() * 0.48))
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor("#1B1B3A"))
    zone = QRectF(bande.left() + 30, bande.top(), centre.x() - r - bande.left() - 50, bande.height())
    p.drawText(zone, Qt.AlignCenter | Qt.TextSingleLine, titre)
    p.end()
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    buf.close()
    return bytes(ba)


def _item(v: str) -> QTableWidgetItem:
    it = QTableWidgetItem(v)
    it.setTextAlignment(Qt.AlignCenter)
    return it


# «معلقات المدير» (توجيه المدير 2026-11-29): اللوحات في مجموعات بعناوين، وكل لوحة بطاقة ملونة بأيقونة ووصف.
GROUPES = (
    ("التعريف بالمؤسسة وبنيتها", "الوثائق المرجعية والتنظيمية الخاصة بالمؤسسة", "maison", "#2563EB",
     ("fiche", "structure_ped", "tanzim", "structure_mat")),
    ("المجالس والجمعيات", "تركيبة المجالس وأعضاء مكاتب الجمعيات", "personnes", "#7C3AED",
     ("conseil_ped", "conseil_gestion", "najah", "sportive")),
    ("الحياة المدرسية", "الأندية التربوية وخلايا المؤسسة", "valider", "#059669", ("clubs", "cellules")),
    ("البرمجة والجداول", "برنامج العمل السنوي واستعمال الزمن الجماعي", "calendrier", "#D97706",
     ("programme", "emploi")),
)
TUILES = {
    "fiche": ("المعطيات التعريفية والإدارية للمؤسسة", "#0EA5B7", "document"),
    "structure_ped": ("عدد الأقسام في كل مستوى", "#1E88E5", "statistiques"),
    "tanzim": ("الأساتذة والأقسام المسندة وعدد التلاميذ", "#8E2C3A", "personnes"),
    "structure_mat": ("الحجرات والمرافق ومكوّنات المؤسسة", "#5B6B7F", "maison"),
    "conseil_ped": ("أعضاء المجلس التربوي وصفاتهم", "#4F46E5", "personnes"),
    "conseil_gestion": ("أعضاء مجلس التدبير وصفاتهم", "#7C3AED", "personnes"),
    "najah": ("مكتب الجمعية ومهام أعضائه", "#22A06B", "valider"),
    "sportive": ("مكتب الجمعية الرياضية المدرسية", "#2B7BD6", "valider"),
    "clubs": ("الأندية ومنسقوها ومنسق التعاونية", "#F59E0B", "apercu"),
    "cellules": ("خلية اليقظة وخلية الإنصات وأعضاؤهما", "#E5484D", "rappel"),
    "programme": ("المحطات المؤرخة للموسم الدراسي", "#D6408B", "calendrier"),
    "emploi": ("حصص الأساتذة صباحاً ومساءً", "#C98A12", "calendrier"),
}


class TuileLavha(QFrame):
    """بطاقة لوحة: تدرج لوني، أيقونة بيضاء في مربع شفاف، العنوان والوصف. النقر يفتح اللوحة للتحرير."""
    clique = Signal(str)

    def __init__(self, cle: str, titre: str, sous: str, couleur: str, picto: str, parent=None):
        super().__init__(parent)
        from idara.ui import pictos
        self.cle = cle
        self.setObjectName("tuileLavha")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(78)
        self.setMinimumWidth(230)
        c = QColor(couleur)
        self.setStyleSheet(
            f"QFrame#tuileLavha {{ background: qlineargradient(x1:1, y1:0, x2:0, y2:1, stop:0 {c.lighter(112).name()}, "
            f"stop:1 {c.darker(118).name()}); border-radius: 12px; border: none; }}"
            f"QFrame#tuileLavha:hover {{ background: {c.darker(125).name()}; }}"
            "QLabel { background: transparent; color: white; }")
        h = QHBoxLayout(self)
        h.setContentsMargins(14, 10, 14, 10)
        h.setSpacing(12)
        ic = QLabel()
        ic.setFixedSize(42, 42)
        ic.setAlignment(Qt.AlignCenter)
        ic.setStyleSheet("background: rgba(255,255,255,46); border-radius: 10px;")
        ic.setPixmap(pictos.pixmap(picto, "#FFFFFF", 22, 2.1))
        h.addWidget(ic)
        v = QVBoxLayout()
        v.setSpacing(2)
        t = QLabel(titre)
        t.setStyleSheet("font-weight: 800; font-size: 11.5pt;")
        t.setWordWrap(True)
        s = QLabel(sous)
        s.setStyleSheet("font-size: 9pt; color: rgba(255,255,255,215);")
        s.setWordWrap(True)
        v.addWidget(t)
        v.addWidget(s)
        h.addLayout(v, 1)
        self.setToolTip("انقر لفتح اللوحة وتحريرها")

    def mouseReleaseEvent(self, e):   # noqa: N802
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clique.emit(self.cle)
        super().mouseReleaseEvent(e)


class PageSabboura(QWidget):
    def __init__(self, fenetre):
        super().__init__()
        self.f = fenetre
        self.cle: str | None = None
        self.editeurs: dict[str, QLineEdit] = {}
        self._anciens: list[QWidget] = []
        self.table: TableauRapide | None = None
        self.note: QLineEdit | None = None
        racine, self.message = _page(
            "السبورة المرجعية", "لوحات تُعلَّق في مكتب الإدارة على شكل نموذجكم. تُملأ من معطيات البرنامج، وتُكمل "
                                "يدوياً، وتُطبع لوحة لوحة أو كاملة.")
        self.setLayout(racine)
        h = QHBoxLayout()
        b = QPushButton("توليد السبورة كاملة")
        b.setObjectName("principal")
        b.clicked.connect(lambda: self.generer(tout=True))
        h.addWidget(b)
        h.addStretch()
        racine.addLayout(h)
        corps = QHBoxLayout()
        corps.setSpacing(20)
        c, v = carte("اللوحات")
        self.liste = QListWidget()
        self.liste.setMinimumHeight(460)
        for l in sb.LAVHAT:
            it = QListWidgetItem(l.titre)
            it.setData(Qt.UserRole, l.cle)
            self.liste.addItem(it)
        self.liste.currentItemChanged.connect(lambda cur, _: self._choisir(cur))
        v.addWidget(self.liste, 1)
        corps.addWidget(c, 3)
        self.c_ed, self.v_ed = carte()
        self.titre = QLabel()
        self.titre.setObjectName("titreCarte")
        self.v_ed.addWidget(self.titre)
        self.source = QLabel()
        self.source.setObjectName("etiquette")
        self.source.setWordWrap(True)
        self.v_ed.addWidget(self.source)
        self.zone = QVBoxLayout()
        self.v_ed.addLayout(self.zone)
        h = QHBoxLayout()
        self.b_enr = QPushButton("حفظ")
        self.b_enr.setObjectName("principal")
        self.b_enr.clicked.connect(lambda: self.enregistrer(afficher=True))
        self.b_ajouter = QPushButton("إضافة سطر")
        self.b_ajouter.clicked.connect(self.ajouter_ligne)
        self.b_supprimer = bouton("حذف الأسطر المحددة")
        self.b_supprimer.clicked.connect(self.supprimer_lignes)
        self.b_actualiser = QPushButton("تحديث من البرنامج")
        self.b_actualiser.setToolTip("يعيد ما يأتي من البرنامج ويحتفظ بما أدخلتموه يدوياً")
        self.b_actualiser.clicked.connect(self.actualiser)
        b_gen = QPushButton("توليد هذه اللوحة")
        b_gen.clicked.connect(lambda: self.generer())
        for w in (self.b_enr, self.b_ajouter, self.b_supprimer, self.b_actualiser, b_gen):
            h.addWidget(w)
        h.addStretch()
        self.v_ed.addLayout(h)
        self.v_ed.addStretch()
        corps.addWidget(self.c_ed, 7)
        racine.addLayout(corps, 1)
        # توجيه المدير 2026-11-23: تحرير اللوحة في نافذة منبثقة (نقرتان على اللوحة أو الزر)
        from idara.ui.vitrine import bouton_couleur, en_fenetre
        self.fiche_lavha = en_fenetre(self, self.c_ed, "اللوحة", "", 1100, ("enregistrer",))
        self.liste.itemDoubleClicked.connect(lambda _: self.ouvrir_lavha())
        self.b_editer = bouton_couleur("تحرير اللوحة المحددة", "#1565C0", "modifier")
        self.b_editer.clicked.connect(lambda: self.ouvrir_lavha())
        v.addWidget(self.b_editer)
        self.liste.setCurrentRow(0)
        # «معلقات المدير»: مجموعات بعناوين، وبطاقة ملونة لكل لوحة (القائمة القديمة تبقى للتنقل الداخلي فقط)
        c.hide()
        from idara.ui import vue_eleve as vu
        zone = QWidget()
        zone.setObjectName("vueEleve")
        zone.setAttribute(Qt.WA_StyledBackground, True)
        zone.setStyleSheet(vu.STYLE + "QWidget#vueEleve { background: transparent; }")
        zv = QVBoxLayout(zone)
        zv.setContentsMargins(0, 0, 0, 0)
        zv.setSpacing(16)
        info = QLabel("اختر اللوحة: تُفتح في نافذة للتحرير، ثم «توليد هذه اللوحة» أو «توليد السبورة كاملة».")
        info.setObjectName("ligneInfo")
        info.setWordWrap(True)
        zv.addWidget(info)
        self.tuiles: dict[str, TuileLavha] = {}
        for titre_g, sous_g, picto_g, coul_g, cles in GROUPES:
            cg = vu.CarteSection(titre_g, sous_g, picto_g, coul_g)
            g = QGridLayout()
            g.setSpacing(12)
            for n, cle in enumerate(cles):
                sous, coul, pic = TUILES[cle]
                tu = TuileLavha(cle, sb.PAR_CLE[cle].titre, sous, coul, pic)
                tu.clique.connect(self.ouvrir_cle)
                self.tuiles[cle] = tu
                g.addWidget(tu, n // 4, n % 4)
            for j in range(4):
                g.setColumnStretch(j, 1)
            cg.corps.addLayout(g)
            zv.addWidget(cg)
        racine.insertWidget(racine.count() - 1, zone)

    def ouvrir_cle(self, cle: str):
        """النقر على بطاقة لوحة: تُختار في القائمة (فيُحفظ ما قبلها) ثم تُفتح نافذتها."""
        n = [l.cle for l in sb.LAVHAT].index(cle)
        self.liste.setCurrentRow(n)
        return self.ouvrir_lavha()

    def ouvrir_lavha(self):
        if self.liste.currentItem() is None:
            return None
        self.fiche_lavha.definir_titre(self.titre.text() or "اللوحة")
        return self.fiche_lavha.ouvrir()

    def rafraichir(self) -> None:
        if self.cle:
            self.afficher(self.cle)

    def _choisir(self, it) -> None:
        if self.cle:
            self.enregistrer()
        if it is not None:
            self.afficher(it.data(Qt.UserRole))

    def afficher(self, cle: str, donnees: dict | None = None) -> None:
        l = sb.PAR_CLE[cle]
        d = donnees or sb.lire(self.f.conn, cle)
        self.cle = None
        for w in self._anciens:
            w.hide()
            w.setParent(None)
            w.deleteLater()
        self._anciens, self.editeurs, self.table, self.note = [], {}, None, None
        self.titre.setText(l.titre)
        self.source.setText("المصدر: " + l.source)
        contenu = QWidget()
        v = QVBoxLayout(contenu)
        v.setContentsMargins(0, 0, 0, 0)
        if l.nature == "fiche":
            g = QGridLayout()
            g.setHorizontalSpacing(14)
            g.setVerticalSpacing(4)
            for i, c in enumerate(l.champs):
                w = QLineEdit(d["champs"].get(c.cle, ""))
                self.editeurs[c.cle] = w
                g.addWidget(etiquette(c.libelle, w), (i // 3) * 2, i % 3)
                g.addWidget(w, (i // 3) * 2 + 1, i % 3)
            v.addLayout(g)
        else:
            t = TableauRapide(0, len(l.colonnes))
            t.setHorizontalHeaderLabels([c.replace(": ", "\n") for c in l.colonnes])
            t.setEditTriggers(QAbstractItemView.AllEditTriggers)
            t.setSelectionBehavior(QAbstractItemView.SelectRows)
            t.horizontalHeader().setStretchLastSection(True)
            t.setRowCount(len(d["lignes"]))
            for i, x in enumerate(d["lignes"]):
                for j, val in enumerate(x):
                    t.setItem(i, j, _item(val))
            t.setMinimumHeight(380)
            v.addWidget(t)
            self.table = t
            if l.note:
                self.note = QLineEdit(d.get("note", ""))
                v.addWidget(etiquette(l.note, self.note))
                v.addWidget(self.note)
        contenu.layout().activate()
        contenu.setMinimumHeight(contenu.layout().totalMinimumSize().height())
        self.zone.addWidget(contenu)
        self._anciens.append(contenu)
        for b in (self.b_ajouter, self.b_supprimer):
            b.setVisible(l.nature != "fiche")
        self.b_actualiser.setVisible(cle in sb.AUTO)
        self.cle = cle

    def donnees(self) -> dict:
        champs = {k: w.text() for k, w in self.editeurs.items()}
        lignes = []
        if self.table is not None:
            self.table.setCurrentItem(None)
            for i in range(self.table.rowCount()):
                lignes.append([(self.table.item(i, j).text() if self.table.item(i, j) else "")
                               for j in range(self.table.columnCount())])
        return {"champs": champs, "lignes": lignes, "note": self.note.text() if self.note else ""}

    def enregistrer(self, afficher: bool = False) -> bool:
        if self.cle is None:
            return False
        sb.enregistrer(self.f.conn, self.cle, self.donnees())
        if afficher:
            message(self.message, f"حُفظت لوحة «{sb.PAR_CLE[self.cle].titre}».")
        return True

    def ajouter_ligne(self) -> None:
        if self.table is not None:
            n = self.table.rowCount()
            self.table.insertRow(n)
            for j in range(self.table.columnCount()):
                self.table.setItem(n, j, _item(""))
            self.table.setCurrentCell(n, 0)

    def supprimer_lignes(self) -> None:
        if self.table is not None:
            for r in sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True):
                self.table.removeRow(r)

    def actualiser(self) -> None:
        if self.cle is None:
            return
        self.enregistrer()
        cle = self.cle
        self.afficher(cle, sb.actualiser(self.f.conn, cle))
        message(self.message, "حُدّثت اللوحة من معطيات البرنامج، وبقي ما أدخلتموه يدوياً.")

    def generer(self, tout: bool = False):
        self.enregistrer()
        cles = [l.cle for l in sb.LAVHAT] if tout else ([self.cle] if self.cle else [])
        if not cles:
            return None
        try:
            rubans = {c: ruban_png(sb.PAR_CLE[c].titre) for c in cles}
            chemin = sb.generer(self.f.conn, self.f.dossier, cles, rubans)
        except (sb.ErreurSabboura, OSError) as e:
            message(self.message, str(e), True)
            return None
        message(self.message, f"وُلّدت {'السبورة المرجعية كاملة' if tout else 'اللوحة'}: ⁦{chemin.name}⁩ "
                              "(في الأرشيف، مجلد «السبورة المرجعية»).")
        try:
            bureautique.ouvrir(chemin)
        except OSError:
            pass
        return chemin
