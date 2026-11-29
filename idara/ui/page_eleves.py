"""صفحة التلاميذ: البحث بالرمز أو الاسم، البطاقة، ثم توليد الوثيقة المطلوبة."""

from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QDateEdit, QDialog, QDialogButtonBox,
                               QFormLayout, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QRadioButton, QVBoxLayout, QWidget)

from idara.services import bureautique
from idara.services import calendrier as cal
from idara.services import documents as dc
from idara.services import eleves as el
from idara.services import textes as tx
from idara.ui.composants import carte, entete
from idara.ui.formulaires import champ, etiquette
from idara.ui.saisie import ChampDate, cellule, message, tableau
from idara.ui.vitrine import CarteDocument, FenetreFiche, bouton_couleur

# معرض الوثائق (طلب المدير 2026-11-18): (المفتاح، العنوان، الوصف، اللون، الأيقونة)
DOCUMENTS = [
    ("vacances", "شهادة العطلة", "للسفر خلال العطل، بالفرنسية، والعطل تُقترح من المقرر الوزاري.", "#1565C0",
     "calendrier"),
    ("visite", "ورقة الزيارة الطبية", "لتوجيه التلميذ إلى الطبيب أو المركز الصحي.", "#00838F", "valider"),
    ("convocation", "استدعاء ولي الأمر", "استدعاء فردي، أو لعدة تلاميذ في ملف واحد.", "#6A1B9A", "rappel"),
    ("portes", "استدعاءات الأبواب المفتوحة", "الأبواب المفتوحة رقم 1 إلى 4، بعدد يختاره المدير في الصفحة.",
     "#2E7D32", "ouvrir"),
    ("rencontre", "استدعاءات اللقاء التواصلي", "اللقاء التواصلي رقم 01 إلى 05 مع أولياء الأمور.", "#EF6C00",
     "personnes"),
    ("ag_parents", "استدعاءات الجمع العام", "الجمع العام لجمعية أمهات وآباء وأولياء التلاميذ.", "#AD1457",
     "personnes"),
    ("fiche", "بطاقة التلميذ: تتبع المسار", "الرائزان والمراحل بمبيانات، لتلميذ أو لقسم كامل.", "#3949AB",
     "statistiques"),
    ("ancien", "الشهادة المدرسية (ما قبل مسار)", "للتلاميذ القدامى غير المسجلين في منظومة مسار.", "#5D4037",
     "document"),
    ("dossier", "طلب ملف التلميذ أو إرساله", "مراسلات الوافدين والمغادرين وتتبع ملفاتهم.", "#455A64",
     "envoyer"),
]
PAGES_DOCS = {"fiche": "بطاقة التلميذ", "ancien": "التلاميذ القدامى", "dossier": "حركية التلاميذ"}


def _qdate(d: date) -> QDate:
    return QDate(d.year, d.month, d.day)


def _pydate(q: QDate) -> date:
    return date(q.year(), q.month(), q.day())


class DialogueVacances(QDialog):
    """فترة العطلة التي تشملها الشهادة، وتاريخ التحرير."""

    def __init__(self, nom: str, parent=None, vacances: list | None = None):
        super().__init__(parent)
        self.setWindowTitle("شهادة العطلة")
        self.setLayoutDirection(Qt.RightToLeft)
        v = QVBoxLayout(self)
        v.addWidget(QLabel(f"شهادة العطلة لـ: {nom}"))
        f = QFormLayout()
        aujourdhui = date.today()
        self.du, self.au, self.le = QDateEdit(), QDateEdit(), QDateEdit()
        for w, d in ((self.du, aujourdhui), (self.au, aujourdhui + timedelta(days=14)), (self.le, aujourdhui)):
            w.setCalendarPopup(True)
            w.setLayoutDirection(Qt.LeftToRight)
            w.setDisplayFormat("dd/MM/yyyy")
            w.setDate(_qdate(d))
        # اقتراح العطل من المقرر الوزاري المرفق بالبرنامج (قرار مؤجل منذ 2026-11-01، أُنجز 2026-11-03)
        self.choix = QComboBox()
        self.choix.addItem("— إدخال يدوي —", None)
        for s in vacances or []:
            self.choix.addItem(f"{s.titre} ({s.periode})", (s.debut, s.fin))
        self.choix.currentIndexChanged.connect(self._choisir)
        if vacances:
            f.addRow("عطلة من المقرر", self.choix)
            prochaine = next((i for i, s in enumerate(vacances, start=1) if s.fin >= aujourdhui), None)
            if prochaine:
                self.choix.setCurrentIndex(prochaine)
        f.addRow("بداية العطلة *", self.du)
        f.addRow("نهاية العطلة *", self.au)
        f.addRow("تاريخ التحرير", self.le)
        v.addLayout(f)
        self.erreur = QLabel()
        self.erreur.setObjectName("erreur")
        self.erreur.hide()
        v.addWidget(self.erreur)
        b = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        b.button(QDialogButtonBox.Ok).setText("توليد الشهادة")
        b.button(QDialogButtonBox.Cancel).setText("إلغاء")
        b.accepted.connect(self._ok)
        b.rejected.connect(self.reject)
        v.addWidget(b)

    def _choisir(self, _=None) -> None:
        d = self.choix.currentData()
        if d:
            self.du.setDate(_qdate(d[0]))
            self.au.setDate(_qdate(d[1]))

    def valeurs(self) -> tuple[date, date, date]:
        return _pydate(self.du.date()), _pydate(self.au.date()), _pydate(self.le.date())

    def _ok(self) -> None:
        du, au, _ = self.valeurs()
        if au < du:
            message(self.erreur, "نهاية العطلة قبل بدايتها.", True)
            return
        self.accept()


class DialogueStatut(QDialog):
    def __init__(self, nom: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("وضعية التلميذ")
        self.setLayoutDirection(Qt.RightToLeft)
        v = QVBoxLayout(self)
        v.addWidget(QLabel(nom))
        f = QFormLayout()
        self.statut = QComboBox()
        for code in ("parti", "interrompu", "exclu", "non_rejoint", "arrive", "inscrit"):
            self.statut.addItem({"parti": "مغادر (انتقال إلى مؤسسة أخرى)", "interrompu": "منقطع",
                                 "non_rejoint": "غير ملتحق (مسجل في مسار ولم يلتحق)",
                                 "exclu": "مفصول (السبب ومرجع القرار في خانة السبب)",
                                 "arrive": "وافد من مؤسسة أخرى", "inscrit": "يتابع دراسته (إلغاء مغادرة أو انقطاع)"}[code], code)
        self.le = ChampDate()
        self.le.definir(date.today().isoformat())
        self.etab = champ("اسم المؤسسة")
        self.motif = champ()
        f.addRow("الوضعية", self.statut)
        f.addRow("التاريخ", self.le)
        f.addRow("المؤسسة المستقبلة أو الأصلية", self.etab)
        f.addRow("السبب (اختياري)", self.motif)
        v.addLayout(f)
        b = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        b.button(QDialogButtonBox.Ok).setText("تسجيل")
        b.button(QDialogButtonBox.Cancel).setText("إلغاء")
        b.accepted.connect(self.accept)
        b.rejected.connect(self.reject)
        v.addWidget(b)


class ZoneConvocation(QWidget):
    """موعد الحضور وساعته وموضوع الاستدعاء (نموذج المدير 2026-11-29). ما يُترك فارغاً يُملأ باليد في الورقة."""

    def __init__(self, parent=None):
        super().__init__(parent)
        from PySide6.QtWidgets import QCheckBox
        g = QGridLayout(self)
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(14)
        self.date_rdv = ChampDate()
        self.heure = QLineEdit()
        self.heure.setPlaceholderText("مثلاً 09:00")
        self.heure.setMaxLength(12)
        g.addWidget(etiquette("تاريخ الحضور", self.date_rdv), 0, 0)
        g.addWidget(self.date_rdv, 1, 0)
        g.addWidget(etiquette("الساعة", self.heure), 0, 1)
        g.addWidget(self.heure, 1, 1)
        t = QLabel("موضوع الاستدعاء")
        t.setObjectName("etiquette")
        g.addWidget(t, 2, 0, 1, 2)
        self.cases = {}
        for n, (k, lib) in enumerate(dc.MOTIFS_CONVOCATION.items()):
            c = QCheckBox(lib)
            self.cases[k] = c
            g.addWidget(c, 3 + n // 2, n % 2)
        self.autre = QLineEdit()
        self.autre.setPlaceholderText("سبب آخر (اختياري)")
        g.addWidget(self.autre, 3 + (len(self.cases) + 1) // 2, 0, 1, 2)

    def options(self) -> dict:
        return {"date_rdv": self.date_rdv.iso(), "heure": self.heure.text(),
                "motifs": {k for k, c in self.cases.items() if c.isChecked()}, "autre": self.autre.text()}


class DialogueConvocation(QDialog):
    """استدعاء ولي أمر التلميذ أو التلاميذ المحددين: الموعد وموضوع الاستدعاء ثم التوليد."""

    def __init__(self, page, ids: list[int]):
        super().__init__(page)
        self.page, self.ids = page, ids
        self.setWindowTitle("استدعاء ولي الأمر")
        self.setLayoutDirection(Qt.RightToLeft)
        self.setModal(True)
        self.setProperty("cederDocument", True)
        v = QVBoxLayout(self)
        v.setContentsMargins(18, 16, 18, 16)
        noms = "، ".join(el.nom_complet(el.fiche(page.f.conn, i)) for i in ids[:4])
        if len(ids) > 4:
            noms += f" و{len(ids) - 4} آخرين"
        v.addWidget(entete("استدعاء ولي الأمر", noms))
        self.zone = ZoneConvocation()
        v.addWidget(self.zone)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.hide()
        v.addWidget(self.message)
        h = QHBoxLayout()
        h.addStretch()
        b = QPushButton("إغلاق")
        b.clicked.connect(self.reject)
        h.addWidget(b)
        self.b_generer = bouton_couleur("توليد الاستدعاء", "#4F46E5", "envoyer")
        self.b_generer.clicked.connect(lambda: self.generer())
        h.addWidget(self.b_generer)
        v.addLayout(h)
        self.resize(640, 460)

    def ouvrir(self) -> None:
        self.show()
        self.raise_()

    def generer(self):
        try:
            d = self.zone.options()
        except ValueError:
            message(self.message, "تاريخ الحضور غير صحيح.", True)
            return None
        docs = self.page.convocations(self.ids, d)
        if docs:
            self.accept()
        else:
            message(self.message, self.page.message.text(), True)
        return docs


class DialogueDocEleve(QDialog):
    """نافذة توليد وثيقة تلميذ (طلب المدير 2026-11-18): اختيار التلميذ أو التلاميذ، ثم معطيات الوثيقة، ثم التوليد."""

    def __init__(self, page, cle: str):
        super().__init__(page)
        self.page, self.f, self.cle = page, page.f, cle
        _, titre, desc, coul, picto = next(d for d in DOCUMENTS if d[0] == cle)
        self.setWindowTitle(titre)
        self.setLayoutDirection(Qt.RightToLeft)
        self.setModal(True)
        self.setProperty("cederDocument", True)
        v = QVBoxLayout(self)
        v.setContentsMargins(18, 16, 18, 16)
        v.setSpacing(10)
        e = entete(titre, desc)
        v.addWidget(e)
        self.multiple = cle == "convocation"
        c, cv = carte("التلاميذ المعنيون" if self.multiple else "التلميذ(ة)")
        self.recherche = QLineEdit()
        self.recherche.setPlaceholderText("بحث: الاسم أو رمز مسار")
        self.recherche.setClearButtonEnabled(True)
        self.recherche.textChanged.connect(lambda _: self.chercher())
        cv.addWidget(self.recherche)
        self.table = tableau(["الرمز", "الاسم", "القسم"])
        self.table.setSelectionMode(self.table.SelectionMode.ExtendedSelection if self.multiple
                                    else self.table.SelectionMode.SingleSelection)
        self.table.setMinimumHeight(240)
        self.table.itemSelectionChanged.connect(self._compte)
        cv.addWidget(self.table)
        self.l_choix = QLabel()
        self.l_choix.setObjectName("etiquette")
        cv.addWidget(self.l_choix)
        v.addWidget(c)
        self.zone_vac = None
        if cle == "vacances":
            c2, v2 = carte("فترة العطلة")
            try:
                vac = cal.vacances(self.f.conn)
            except cal.ErreurCalendrier:
                vac = []
            self.choix = QComboBox()
            self.choix.addItem("— إدخال يدوي —", None)
            for st in vac:
                self.choix.addItem(f"{st.titre} ({st.periode})", (st.debut.isoformat(), st.fin.isoformat()))
            self.du, self.au, self.le = ChampDate(), ChampDate(), ChampDate()
            self.le.definir(date.today().isoformat())
            self.choix.currentIndexChanged.connect(lambda _: self._choisir())
            g = QGridLayout()
            g.setHorizontalSpacing(14)
            for k, (lib, w) in enumerate((("عطلة من المقرر", self.choix), ("تاريخ التحرير", self.le),
                                          ("بداية العطلة *", self.du), ("نهاية العطلة *", self.au))):
                g.addWidget(etiquette(lib, w), (k // 2) * 2, k % 2)
                g.addWidget(w, (k // 2) * 2 + 1, k % 2)
            v2.addLayout(g)
            prochaine = next((i for i, st in enumerate(vac, start=1) if st.fin >= date.today()), None)
            if prochaine:
                self.choix.setCurrentIndex(prochaine)
            v.addWidget(c2)
            self.zone_vac = c2
        self.zone_conv = None
        if cle == "convocation":
            c3, v3 = carte("موعد الحضور وموضوع الاستدعاء")
            self.zone_conv = ZoneConvocation()
            v3.addWidget(self.zone_conv)
            v.addWidget(c3)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.hide()
        v.addWidget(self.message)
        h = QHBoxLayout()
        h.addStretch()
        b = QPushButton("إغلاق")
        b.clicked.connect(self.reject)
        h.addWidget(b)
        self.b_generer = bouton_couleur("توليد " + titre, coul, picto)
        self.b_generer.clicked.connect(lambda: self.generer())
        h.addWidget(self.b_generer)
        v.addLayout(h)
        self.lignes: list = []
        self.chercher()
        self.resize(820, 720)

    def ouvrir(self) -> None:
        self.show()
        self.raise_()

    def _choisir(self) -> None:
        d = self.choix.currentData()
        if d:
            self.du.definir(d[0])
            self.au.definir(d[1])

    def chercher(self) -> None:
        u = self.page.barre_unites.unite
        t = self.recherche.text()
        self.lignes = el.rechercher(self.f.conn, t, unite=u, limite=60 if t.strip() else 2000)
        self.table.setRowCount(len(self.lignes))
        for i, r in enumerate(self.lignes):
            for j, x in enumerate((r["code_massar"], el.nom_complet(r), r["classe"] or "—")):
                self.table.setItem(i, j, cellule(x, r["id"]))
        self._compte()

    def ids(self) -> list[int]:
        rows = sorted({i.row() for i in self.table.selectedIndexes()})
        return [self.table.item(r, 0).data(Qt.UserRole) for r in rows]

    def _compte(self) -> None:
        n = len(self.ids())
        self.l_choix.setText(f"المحدَّدون: {n}" + (" (حدد عدة تلاميذ بالضغط على Ctrl أو Shift)" if self.multiple
                                                  else "") if n else "حدد التلميذ من اللائحة.")

    def generer(self):
        ids = self.ids()
        if not ids:
            message(self.message, "حدد تلميذاً واحداً على الأقل.", True)
            return None
        try:
            if self.cle == "vacances":
                du, au, le = self.du.iso(), self.au.iso(), self.le.iso()
                if not du or not au:
                    raise el.ErreurEleve("بداية العطلة ونهايتها إجباريتان.")
                if au < du:
                    raise el.ErreurEleve("نهاية العطلة قبل بدايتها.")
                doc = el.generer_attestation_vacances(self.f.conn, self.f.dossier, ids[0], date.fromisoformat(du),
                                                      date.fromisoformat(au), date.fromisoformat(le) if le else None)
            elif self.cle == "visite":
                doc = el.generer_visite_medicale(self.f.conn, self.f.dossier, ids[0])
            else:
                doc = el.generer_convocations(self.f.conn, self.f.dossier, ids, self.zone_conv.options())[0]
        except ValueError as e:   # ErreurEleve أو تاريخ غير صحيح
            message(self.message, str(e) or "تاريخ غير صحيح.", True)
            return None
        except dc.ErreurDocument as e:
            message(self.message, str(e), True)
            return None
        message(self.message, f"وُلّدت الوثيقة وحُفظت في الأرشيف: \u2066{doc.chemin.name}\u2069")
        self.page.compter_documents()
        if self.page.eleve_id in ids:
            self.page.afficher(self.page.eleve_id)
        try:
            bureautique.ouvrir(doc.chemin)
        except OSError as e:
            message(self.message, f"وُلّدت الوثيقة لكن تعذر فتحها: {e}", True)
        return doc


class DialogueConvocationsOccasion(QDialog):
    """استدعاءات المناسبات (الأبواب المفتوحة، اللقاء التواصلي، الجمع العام) في نافذة منبثقة، بنفس واجهة
    «الإعلام والتواصل» والمناسبة مختارة مسبقاً."""

    def __init__(self, page, occasion: str):
        super().__init__(page)
        from idara.services import convocations as cvs
        from idara.ui.page_communication import VueConvocations
        self.page, self.f = page, page.f
        _, titre, desc, coul, picto = next(d for d in DOCUMENTS if d[0] == occasion)
        self.setWindowTitle(titre)
        self.setLayoutDirection(Qt.RightToLeft)
        self.setModal(True)
        self.setProperty("cederDocument", True)
        v = QVBoxLayout(self)
        v.setContentsMargins(18, 16, 18, 16)
        v.setSpacing(10)
        v.addWidget(entete(titre, desc + " اقتصاد الورق: 1 إلى 8 استدعاءات في الصفحة، بخطوط قص."))
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.hide()
        v.addWidget(self.message)
        self.vue = VueConvocations(self)
        self.vue.occasion.setCurrentIndex(self.vue.occasion.findData(occasion))
        self.vue.rafraichir()
        from PySide6.QtWidgets import QScrollArea
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setFrameShape(QFrame.NoFrame)
        zone.setWidget(self.vue)
        v.addWidget(zone, 1)
        self.occasion = occasion
        assert occasion in cvs.OCCASIONS
        self.resize(900, 820)

    def ouvrir(self) -> None:
        self.show()
        self.raise_()

    def generer(self):
        return self.vue.generer()


class PageEleves(QWidget):
    def __init__(self, fenetre):
        super().__init__()
        self.f = fenetre
        self.eleve_id: int | None = None
        racine = QVBoxLayout(self)
        racine.setContentsMargins(40, 32, 40, 32)
        racine.setSpacing(16)
        racine.addWidget(entete("وثائق التلاميذ", "اختر الوثيقة فتنبثق نافذتها: اختيار التلميذ أو التلاميذ، ثم "
                                                  "المعطيات، ثم التوليد. وتحتها لائحة التلاميذ وبطاقة كل واحد."))
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.hide()
        racine.addWidget(self.message)

        # ---- معرض الوثائق (طلب المدير 2026-11-18) ----
        c, cv = carte("الوثائق التي يمكن توليدها")
        self.cartes_docs: dict[str, CarteDocument] = {}
        g = QGridLayout()
        g.setSpacing(14)
        for i, (k, titre, desc, coul, picto) in enumerate(DOCUMENTS):
            cd = CarteDocument(k, titre, desc, coul, picto)
            cd.clique.connect(self.ouvrir_document)
            self.cartes_docs[k] = cd
            g.addWidget(cd, i // 3, i % 3)
        cv.addLayout(g)
        racine.addWidget(c)

        # البحث والنتائج
        c, cv = carte("لائحة التلاميذ")
        self.recherche = QLineEdit()
        self.recherche.setPlaceholderText("بحث: الاسم أو النسب (بالعربية أو الفرنسية) أو رمز مسار")
        self.recherche.setClearButtonEnabled(True)
        self.recherche.textChanged.connect(self.chercher)
        # المجموعة المدرسية: تلاميذ كل وحدة على حدة، و«المؤسسة كاملة» للجميع (طلب المدير 2026-11-07)
        from idara.ui.unites import BarreUnites
        self.barre_unites = BarreUnites(lambda: self.f.conn, lambda _u: self.chercher(self.recherche.text()))
        cv.addWidget(self.barre_unites)
        cv.addWidget(self.recherche)
        # التصفية حسب المستويات ثم الأقسام (طلب المدير 2026-11-19)
        self.f_niveau: str | None = None
        self.f_classe: str | None = None
        self.barre_niveaux = QHBoxLayout()
        self.barre_niveaux.setSpacing(6)
        cv.addLayout(self.barre_niveaux)
        self.barre_classes = QHBoxLayout()
        self.barre_classes.setSpacing(6)
        cv.addLayout(self.barre_classes)
        self.pilules_niveaux: dict = {}
        self.pilules_classes: dict = {}
        self.resultats = tableau(["الرمز", "الاسم", "المستوى", "القسم", "الوضعية"], etirer=4)
        hh = self.resultats.horizontalHeader()
        hh.setSectionResizeMode(hh.ResizeMode.Interactive)
        hh.setStretchLastSection(True)
        for j, w in enumerate((130, 270, 150, 110)):
            self.resultats.setColumnWidth(j, w)
        self.resultats.setSelectionMode(self.resultats.SelectionMode.ExtendedSelection)
        self.resultats.itemSelectionChanged.connect(self._selection)
        self.resultats.itemDoubleClicked.connect(lambda _: self.ouvrir_fiche())
        self.resultats.setMinimumHeight(380)
        # نسخ الرمز من اللائحة أيضاً: النقر بالزر الأيمن أو Ctrl+C
        from PySide6.QtGui import QAction, QKeySequence
        a = QAction("نسخ رمز مسار", self.resultats)
        a.setShortcut(QKeySequence.Copy)
        a.setShortcutContext(Qt.WidgetShortcut)
        a.triggered.connect(lambda: self.copier_code(depuis_liste=True))
        self.resultats.addAction(a)
        self.resultats.setContextMenuPolicy(Qt.ActionsContextMenu)
        cv.addWidget(self.resultats, 1)
        h = QHBoxLayout()
        self.nb = QLabel()
        self.nb.setObjectName("etiquette")
        h.addWidget(self.nb, 1)
        self.b_ouvrir = QPushButton("فتح بطاقة التلميذ المحدد")
        self.b_ouvrir.setEnabled(False)
        self.b_ouvrir.clicked.connect(lambda: self.ouvrir_fiche())
        h.addWidget(self.b_ouvrir)
        self.b_convocations = QPushButton("استدعاء أولياء أمور المحددين")
        self.b_convocations.setToolTip("حدد عدة تلاميذ بالضغط على Ctrl، ثم ولّد استدعاءاتهم في ملف واحد")
        self.b_convocations.clicked.connect(lambda: self.dialogue_convocation())
        h.addWidget(self.b_convocations)
        cv.addLayout(h)
        racine.addWidget(c, 1)

        # ---- الصفحة الجامعة للتلميذ (توجيه المدير 2026-11-29: مظهر نموذج المدير، والمحتوى من البرنامج) ----
        from PySide6.QtWidgets import QStackedWidget
        from idara.ui import vue_eleve as vu
        self.c_fiche = QWidget()
        self.c_fiche.setObjectName("vueEleve")
        self.c_fiche.setAttribute(Qt.WA_StyledBackground, True)
        self.c_fiche.setStyleSheet(vu.STYLE)
        fv = QVBoxLayout(self.c_fiche)
        fv.setContentsMargins(6, 6, 6, 6)
        fv.setSpacing(18)

        # الرأس: الصورة الرمزية، الاسم، المستوى والقسم، رمز مسار، ثم التبويبات
        tete = QFrame()
        tete.setObjectName("carteVue")
        tv = QVBoxLayout(tete)
        tv.setContentsMargins(24, 20, 24, 20)
        tv.setSpacing(16)
        h = QHBoxLayout()
        h.setSpacing(16)
        self.avatar = vu.Avatar(84)
        h.addWidget(self.avatar, 0, Qt.AlignTop)
        iv = QVBoxLayout()
        iv.setSpacing(4)
        self.titre = QLabel()
        self.titre.setObjectName("nomVue")
        self.l_niveau = QLabel()
        self.l_niveau.setObjectName("niveauVue")
        self.sous_titre = QLabel()
        self.sous_titre.setObjectName("puceVue")
        self.sous_titre.setTextInteractionFlags(Qt.TextSelectableByMouse)
        iv.addWidget(self.titre)
        iv.addWidget(self.l_niveau)
        lc = QHBoxLayout()
        lc.addWidget(self.sous_titre)
        lc.addStretch()
        iv.addLayout(lc)
        h.addLayout(iv)
        h.addStretch(1)
        barre = QFrame()
        barre.setObjectName("barreOnglets")
        bo = QHBoxLayout(barre)
        bo.setContentsMargins(6, 6, 6, 6)
        bo.setSpacing(4)
        self.onglets_vue: list[QPushButton] = []
        for n, (lib, pic) in enumerate((("نظرة عامة", "rappel"), ("الهوية والمسار والوثائق", "document"),
                                         ("أولياء الأمور", "personnes"))):
            b = vu.onglet(lib, pic)
            b.clicked.connect(lambda _=False, k=n: self.choisir_onglet(k))
            self.onglets_vue.append(b)
            bo.addWidget(b)
        h.addWidget(barre, 0, Qt.AlignVCenter)
        tv.addLayout(h)
        lp = QFrame()
        lp.setObjectName("ligneProfs")
        hp = QHBoxLayout(lp)
        hp.setContentsMargins(16, 10, 16, 10)
        hp.setSpacing(12)
        hp.addWidget(vu.pastille_carree("personnes", "#059669", 38))
        t = QLabel("الأساتذة المسندون للقسم")
        t.setObjectName("titreSection")
        hp.addWidget(t)
        self.l_profs = QLabel()
        self.l_profs.setObjectName("ligneInfo")
        self.l_profs.setWordWrap(True)
        hp.addWidget(self.l_profs, 1)
        tv.addWidget(lp)
        fv.addWidget(tete)

        self.pile_vue = QStackedWidget()
        # 1) نظرة عامة: أربع بطاقات
        w0 = QWidget()
        g0 = QGridLayout(w0)
        g0.setContentsMargins(0, 0, 0, 0)
        g0.setSpacing(18)
        self.c_alertes = vu.CarteSection("التنبيهات", "تنبيهات آلية من معطيات التلميذ(ة) في البرنامج", "rappel",
                                         "#D97706")
        self.badge_alertes = vu.badge("مهم", "#D97706")
        self.c_alertes.ajouter_droite(self.badge_alertes)
        self.c_docs = vu.CarteSection("الوثائق المسلمة", "الشهادات والأوراق المولدة لهذا التلميذ(ة)", "document",
                                      "#059669")
        self.badge_docs = vu.badge("0 وثيقة", "#059669")
        self.c_docs.ajouter_droite(self.badge_docs)
        self.c_conv = vu.CarteSection("أرشيف استدعاءات الولي", "سجل الاستدعاءات الرسمية الموجهة لولي الأمر",
                                      "envoyer", vu.INDIGO)
        self.badge_conv = vu.badge("0 استدعاء", vu.INDIGO)
        self.c_conv.ajouter_droite(self.badge_conv)
        self.t_conv = tableau(["الرقم", "تاريخ الإصدار", "السبب", ""], etirer=2)
        self.t_conv.setMinimumHeight(150)
        self.t_conv.cellDoubleClicked.connect(lambda l, _c: self._ouvrir_fichier(self.t_conv.item(l, 0)))
        self.c_conv.corps.addWidget(self.t_conv)
        self.v_conv = vu.etat_vide("envoyer", "لا توجد استدعاءات مؤرشفة", "يُحفظ هنا كل استدعاء يُولَّد للولي")
        self.c_conv.corps.addWidget(self.v_conv)
        self.c_obs = vu.CarteSection("الملاحظات السلوكية", "سجل الانضباط والملاحظات السلوكية للسنة الجارية",
                                     "interdit", "#E11D48")
        self.badge_obs = vu.badge("0 ملاحظة", "#E11D48")
        self.c_obs.ajouter_droite(self.badge_obs)
        self.t_obs = tableau(["التاريخ", "نوع الملاحظة", "التفاصيل والإجراء"], etirer=2)
        self.t_obs.setMinimumHeight(150)
        self.c_obs.corps.addWidget(self.t_obs)
        self.v_obs = vu.etat_vide("valider", "لا توجد ملاحظات مسجلة", "تُسجَّل الملاحظات من «تتبع السلوك»")
        self.c_obs.corps.addWidget(self.v_obs)
        g0.addWidget(self.c_alertes, 0, 0)
        g0.addWidget(self.c_docs, 0, 1)
        g0.addWidget(self.c_conv, 1, 0)
        g0.addWidget(self.c_obs, 1, 1)
        self.pile_vue.addWidget(w0)

        # 2) الهوية والمسار والوثائق
        w1 = QWidget()
        v1 = QHBoxLayout(w1)
        v1.setContentsMargins(0, 0, 0, 0)
        v1.setSpacing(18)
        c_id = vu.CarteSection("الهوية", "كما في منظومة مسار أو كما عُدّلت", "modifier", "#1565C0")
        self.g_identite = QGridLayout()
        self.g_identite.setHorizontalSpacing(10)
        self.g_identite.setVerticalSpacing(8)
        c_id.corps.addLayout(self.g_identite)
        self.verrous = QLabel()
        self.verrous.setObjectName("sousSection")
        self.verrous.setWordWrap(True)
        c_id.corps.addWidget(self.verrous)
        c_id.corps.addStretch()
        v1.addWidget(c_id, 1)
        c_par = vu.CarteSection("المسار الدراسي والوثائق", "السنوات والأقسام، ثم كل وثيقة مولدة (نقرتان لفتحها)",
                                "calendrier", "#7C3AED")
        self.l_parcours = QLabel()
        self.l_parcours.setObjectName("ligneInfo")
        self.l_parcours.setWordWrap(True)
        c_par.corps.addWidget(self.l_parcours)
        self.docs = tableau(["الوثيقة", "التاريخ", ""], etirer=0)
        self.docs.setMinimumHeight(180)
        self.docs.cellDoubleClicked.connect(self._ouvrir_doc)
        c_par.corps.addWidget(self.docs)
        v1.addWidget(c_par, 1)
        self.pile_vue.addWidget(w1)

        # 3) أولياء الأمور
        w2 = QWidget()
        self.g_parents = QHBoxLayout(w2)
        self.g_parents.setContentsMargins(0, 0, 0, 0)
        self.g_parents.setSpacing(18)
        self.pile_vue.addWidget(w2)
        fv.addWidget(self.pile_vue)

        # شريط الإجراءات السريعة
        ba = QFrame()
        ba.setObjectName("barreActions")
        from idara.ui.rihab import FluxLayout
        hb = QHBoxLayout(ba)
        hb.setContentsMargins(20, 14, 20, 14)
        hb.setSpacing(14)
        t = QLabel("إجراءات سريعة")
        t.setObjectName("titreActions")
        hb.addWidget(t, 0, Qt.AlignVCenter)
        zone = QWidget()
        zone.setStyleSheet("background: transparent;")
        ha = FluxLayout(zone, 10, 10)
        hb.addWidget(zone, 1)
        self.b_modifier = bouton_couleur("تعديل المعلومات", "#0284C7", "modifier")
        self.b_modifier.clicked.connect(lambda: self.fiche_identite.ouvrir())
        self.b_convoc = bouton_couleur("استدعاء الولي", vu.INDIGO, "envoyer")
        self.b_convoc.clicked.connect(lambda: self.dialogue_convocation([self.eleve_id]))
        self.b_vacances = bouton_couleur("شهادة العطلة", "#F59E0B", "calendrier")
        self.b_vacances.clicked.connect(self.dialogue_vacances)
        self.b_visite = bouton_couleur("الزيارة الطبية", "#059669", "valider")
        self.b_visite.clicked.connect(self.visite)
        self.b_observation = bouton_couleur("ملاحظة سلوكية", "#E11D48", "ajouter")
        self.b_observation.clicked.connect(self.nouvelle_observation)
        self.b_statut = bouton_couleur("الوضعية", "#9333EA", "sortie", "مغادرة، انقطاع، فصل...")
        self.b_statut.clicked.connect(self.dialogue_statut)
        self.b_copier = bouton_couleur("نسخ رمز مسار", "#0891B2", "exporter",
                                       "ينسخ رمز مسار التلميذ للصقه حيث تشاء (Ctrl+V)")
        self.b_copier.clicked.connect(lambda: self.copier_code())
        self.b_suivi = bouton_couleur("تتبع التعلمات", "#1E293B", "statistiques", "بطاقة التلميذ: الروائز والمراحل")
        self.b_suivi.clicked.connect(self.ouvrir_suivi)
        for b in (self.b_modifier, self.b_convoc, self.b_vacances, self.b_visite, self.b_observation, self.b_statut,
                  self.b_copier, self.b_suivi):
            ha.addWidget(b)
        fv.addWidget(ba)
        fv.addStretch()

        # نافذة تعديل الهوية (الإدخال عبر نافذة منبثقة)
        w_id = QWidget()
        iv = QVBoxLayout(w_id)
        g = QGridLayout()
        g.setHorizontalSpacing(16)
        self.c_nom_ar, self.c_prenom_ar = champ(), champ()
        self.c_nom_fr, self.c_prenom_fr = champ(ltr=True), champ(ltr=True)
        self.c_lieu_ar, self.c_lieu_fr = champ(), champ(ltr=True)
        self.c_date = ChampDate()
        self.r_m, self.r_f = QRadioButton("ذكر"), QRadioButton("أنثى")
        grp = QButtonGroup(self)
        grp.addButton(self.r_m)
        grp.addButton(self.r_f)
        sexe = QHBoxLayout()
        sexe.addWidget(self.r_m)
        sexe.addWidget(self.r_f)
        sexe.addStretch()
        champs = [("النسب", self.c_nom_ar), ("الاسم", self.c_prenom_ar), ("Nom", self.c_nom_fr),
                  ("Prénom", self.c_prenom_fr), ("مكان الازدياد", self.c_lieu_ar),
                  ("Lieu de naissance", self.c_lieu_fr), ("تاريخ الازدياد", self.c_date)]
        for i, (lib, w) in enumerate(champs):
            g.addWidget(etiquette(lib, w), (i // 2) * 2, i % 2)
            g.addWidget(w, (i // 2) * 2 + 1, i % 2)
        g.addWidget(etiquette("النوع"), 6, 1)
        g.addLayout(sexe, 7, 1)
        iv.addLayout(g)
        b = QPushButton("حفظ التعديلات")
        b.setObjectName("principal")
        b.clicked.connect(lambda: self.enregistrer() is not None and self.fiche_identite.hide())
        iv.addWidget(b, 0, Qt.AlignLeft)
        iv.addStretch()
        self.fiche_identite = FenetreFiche(self, "تعديل معلومات التلميذ",
                                           "ما تعدّله هنا لا يمحوه الاستيراد اللاحق من مسار.", w_id, 760)
        self.fiche = FenetreFiche(self, "بطاقة التلميذ", "", self.c_fiche, 1280)
        self.fiche.entete.sous.hide()
        self.c_fiche.hide()   # بعد وضعها في النافذة: منطقة التمرير تُظهرها
        self.choisir_onglet(0)
        self.chercher("")
        self.compter_documents()

    # ---------- البحث ----------

    def rafraichir(self) -> None:
        self.compter_documents()
        self.barre_unites.actualiser()
        self.chercher(self.recherche.text())
        if self.eleve_id:
            self.afficher(self.eleve_id)

    def _niveaux(self) -> dict[str, str]:
        if not hasattr(self, "_lib_niveaux"):
            self._lib_niveaux = {r["code"]: r["libelle_ar"] for r in
                                 self.f.conn.execute("SELECT code, libelle_ar FROM niveau ORDER BY ordre")}
        return self._lib_niveaux

    def _pilule(self, texte: str, actif: bool, fn) -> QPushButton:
        b = QPushButton(texte)
        b.setObjectName("pilule")
        b.setCheckable(True)
        b.setChecked(actif)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(fn)
        return b

    def _vider(self, lay) -> None:
        while lay.count():
            it = lay.takeAt(0)
            if it.widget() is not None:
                it.widget().deleteLater()

    def _barres_filtre(self, tous) -> None:
        """أزرار المستويات (ما له تلاميذ)، ثم أقسام المستوى المختار."""
        libs = self._niveaux()
        niveaux = [k for k in libs if any(r["niveau"] == k for r in tous)]
        self._vider(self.barre_niveaux)
        self.pilules_niveaux = {}
        self.barre_niveaux.addWidget(QLabel("المستوى:"))
        for k in [None, *niveaux]:
            b = self._pilule("كل المستويات" if k is None else libs[k], k == self.f_niveau,
                             lambda _=False, x=k: self.filtrer_niveau(x))
            self.pilules_niveaux[k] = b
            self.barre_niveaux.addWidget(b)
        self.barre_niveaux.addStretch()
        classes = sorted({r["classe"] for r in tous if r["classe"]
                          and (self.f_niveau is None or r["niveau"] == self.f_niveau)})
        self._vider(self.barre_classes)
        self.pilules_classes = {}
        self.barre_classes.addWidget(QLabel("القسم:"))
        for k in [None, *classes]:
            b = self._pilule("كل الأقسام" if k is None else k, k == self.f_classe,
                             lambda _=False, x=k: self.filtrer_classe(x))
            self.pilules_classes[k] = b
            self.barre_classes.addWidget(b)
        self.barre_classes.addStretch()

    def filtrer_niveau(self, k: str | None) -> None:
        self.f_niveau, self.f_classe = k, None
        self.chercher(self.recherche.text())

    def filtrer_classe(self, k: str | None) -> None:
        self.f_classe = k
        self.chercher(self.recherche.text())

    def chercher(self, texte: str) -> None:
        u = self.barre_unites.unite if hasattr(self, "barre_unites") else None
        tous = el.rechercher(self.f.conn, texte, unite=u, limite=60 if texte.strip() else 2000)
        if hasattr(self, "barre_niveaux"):
            self._barres_filtre(tous)
        fn, fc = getattr(self, "f_niveau", None), getattr(self, "f_classe", None)
        lignes = [r for r in tous if (fn is None or r["niveau"] == fn) and (fc is None or r["classe"] == fc)]
        libs = self._niveaux()
        self.resultats.setRowCount(len(lignes))
        for i, r in enumerate(lignes):
            for j, v in enumerate([r["code_massar"], el.nom_complet(r), libs.get(r["niveau"], "—"),
                                   r["classe"] or "—", el.STATUTS.get(r["statut"], "غير مسجل")]):
                self.resultats.setItem(i, j, cellule(v, r["id"]))
        portee = f" · {u}" if u else ""
        portee += f" · {fc}" if fc else (f" · {libs.get(fn, fn)}" if fn else "")
        self.nb.setText(f"{len(lignes)} نتيجة{portee}" if texte.strip() else
                        f"تلاميذ السنة الجارية{portee}: {len(lignes)}")

    def _selection(self) -> None:
        ids = self.ids_selectionnes()
        self.b_ouvrir.setEnabled(len(ids) == 1)
        if len(ids) == 1:
            self.afficher(ids[0])

    def ouvrir_fiche(self, eleve_id: int | None = None) -> FenetreFiche | None:
        if eleve_id is not None:
            self.afficher(eleve_id)
        if not self.eleve_id:
            return None
        self.fiche.definir_titre("بطاقة التلميذ: " + self.titre.text())
        self.choisir_onglet(0)
        self.fiche.ouvrir()
        return self.fiche

    # ---------- معرض الوثائق ----------

    def compter_documents(self) -> None:
        for k, code in (("vacances", "attestation_vacances"), ("visite", "visite_medicale"),
                        ("convocation", "convocation_parent")):
            r = self.f.conn.execute("SELECT COUNT(*) FROM document_genere d JOIN modele_document m ON "
                                    "m.id=d.modele_id WHERE m.code=?", (code,)).fetchone()
            self.cartes_docs[k].definir_compte(r[0] if r else 0)

    def ouvrir_document(self, cle: str, ouvrir: bool = True):
        """الضغط على وثيقة في المعرض: نافذتها المنبثقة، أو صفحتها إن كانت لها صفحة خاصة."""
        if cle in PAGES_DOCS:
            self.f.aller_a(PAGES_DOCS[cle])
            return None
        if cle in ("portes", "rencontre", "ag_parents"):
            d = DialogueConvocationsOccasion(self, cle)
        else:
            d = DialogueDocEleve(self, cle)
        self.dialogue = d
        if ouvrir:
            d.ouvrir()
        return d

    def ids_selectionnes(self) -> list[int]:
        lignes = sorted({i.row() for i in self.resultats.selectedIndexes()})
        return [self.resultats.item(r, 0).data(Qt.UserRole) for r in lignes]

    # ---------- البطاقة ----------

    def copier_code(self, depuis_liste: bool = False) -> str | None:
        """ينسخ رمز مسار التلميذ المعروض (أو المحدد في اللائحة) إلى الحافظة."""
        from PySide6.QtWidgets import QApplication
        ids = self.ids_selectionnes()
        eid = (ids[0] if ids else None) if depuis_liste else (self.eleve_id or (ids[0] if ids else None))
        if not eid:
            return None
        code = el.fiche(self.f.conn, eid)["code_massar"]
        QApplication.clipboard().setText(code)
        message(self.message, f"نُسخ رمز مسار \u2066{code}\u2069: الصقه حيث تشاء (Ctrl+V).")
        return code

    def afficher(self, eleve_id: int) -> None:
        from idara.services import parents as pa
        from idara.services import vue_eleve as ve
        from idara.ui import vue_eleve as vu
        self.eleve_id = eleve_id
        r = el.fiche(self.f.conn, eleve_id)
        v = ve.vue_ensemble(self.f.conn, eleve_id)
        self.titre.setText(el.nom_complet(r))
        self.avatar.definir(v["initiales"], r["sexe"])
        niveau = tx.niveau_ar(r["niveau"]) if r["niveau"] in tx.NIVEAUX else "المستوى غير محدد"
        if r["niveau"] and not r["niveau_confirme"]:
            niveau += " (مقترح، لم يُؤكَّد)"
        self.l_niveau.setText(f"{niveau} — القسم \u2066{r['classe'] or 'غير مسند'}\u2069 · "
                              f"{el.STATUTS.get(r['statut'], 'غير مسجل في السنة الجارية')}")
        self.sous_titre.setText(f"رمز مسار: \u2066{r['code_massar']}\u2069    الوضعية: "
                                f"{el.STATUTS.get(r['statut'], 'غير مسجل في السنة الجارية')}")
        profs = v["enseignants"]
        self.l_profs.setText("   ·   ".join(f"{e['nom']}" + (f" ({e['matiere']})" if e["matiere"] else "")
                                           for e in profs) if profs
                             else "لا يوجد أستاذ مسند لهذا القسم ضمن بطاقات الموظفين.")
        # التنبيهات
        vu.vider(self.c_alertes.corps)
        al = v["alertes"]
        self.badge_alertes.setVisible(any(n == "important" for _, n in al))
        for texte, niveau_al in al:
            lab = QLabel(texte)
            lab.setObjectName("alerteImportante" if niveau_al == "important" else "alerteInfo")
            lab.setWordWrap(True)
            self.c_alertes.corps.addWidget(lab)
        if not al:
            self.c_alertes.corps.addWidget(vu.etat_vide("valider", "لا توجد تنبيهات",
                                                        "معطيات التلميذ(ة) مكتملة في البرنامج"))
        self.c_alertes.corps.addStretch()
        # الوثائق المسلمة
        vu.vider(self.c_docs.corps)
        dl = v["documents"]
        self.badge_docs.setText(f"{len(dl)} وثيقة")
        for d in dl[:5]:
            lab = QLabel(f"{d['titre']}   ·   {tx.date_chiffres(d['date_generation'][:10])}")
            lab.setObjectName("ligneInfo")
            self.c_docs.corps.addWidget(lab)
        if len(dl) > 5:
            lab = QLabel(f"و{len(dl) - 5} وثائق أخرى في تبويب «الهوية والمسار والوثائق».")
            lab.setObjectName("sousSection")
            self.c_docs.corps.addWidget(lab)
        if not dl:
            self.c_docs.corps.addWidget(vu.etat_vide("ouvrir", "لا توجد وثائق مسلمة",
                                                     "تظهر هنا الشهادات والأوراق المولدة من الإجراءات السريعة"))
        self.c_docs.corps.addStretch()
        # الاستدعاءات
        cv_ = v["convocations"]
        self.badge_conv.setText(f"{len(cv_)} استدعاء")
        self.t_conv.setRowCount(len(cv_))
        for n, c in enumerate(cv_):
            self.t_conv.setItem(n, 0, cellule(str(len(cv_) - n), c["fichier_archive"]))
            self.t_conv.setItem(n, 1, cellule(tx.date_chiffres(c["date_generation"][:10])))
            self.t_conv.setItem(n, 2, cellule(c["motif"] or "استدعاء مباشر"))
            self.t_conv.setItem(n, 3, cellule("فتح ↵"))
        self.t_conv.setVisible(bool(cv_))
        self.v_conv.setVisible(not cv_)
        # الملاحظات
        ob = v["observations"]
        self.badge_obs.setText(f"{len(ob)} ملاحظة")
        self.t_obs.setRowCount(len(ob))
        for n, o in enumerate(ob):
            self.t_obs.setItem(n, 0, cellule(tx.date_chiffres(o["date_obs"])))
            self.t_obs.setItem(n, 1, cellule(o["nature"]))
            self.t_obs.setItem(n, 2, cellule(" · ".join(x for x in (o["description"], o["mesure"]) if x)))
        self.t_obs.setVisible(bool(ob))
        self.v_obs.setVisible(not ob)
        # الهوية (للاطلاع) وحقول نافذة التعديل
        self.c_nom_ar.setText(r["nom_ar"] or "")
        self.c_prenom_ar.setText(r["prenom_ar"] or "")
        self.c_nom_fr.setText(r["nom_fr"] or "")
        self.c_prenom_fr.setText(r["prenom_fr"] or "")
        self.c_lieu_ar.setText(r["lieu_ar"] or "")
        self.c_lieu_fr.setText(r["lieu_fr"] or "")
        self.c_date.definir(r["date_naissance"])
        (self.r_f if r["sexe"] == "F" else self.r_m).setChecked(True)
        vu.vider(self.g_identite)
        infos = [("النسب", r["nom_ar"]), ("الاسم", r["prenom_ar"]), ("Nom", r["nom_fr"]), ("Prénom", r["prenom_fr"]),
                 ("تاريخ الازدياد", tx.date_chiffres(r["date_naissance"]) if r["date_naissance"] else ""),
                 ("مكان الازدياد", r["lieu_ar"] or r["lieu_fr"]), ("النوع", "أنثى" if r["sexe"] == "F" else "ذكر"),
                 ("رمز مسار", f"\u2066{r['code_massar']}\u2069"),
                 ("رقم التسجيل", r["num_registre"] or "")]
        for n, (lib, val) in enumerate(infos):
            a = QLabel(lib)
            a.setObjectName("sousSection")
            b = QLabel(val or "غير مسجل")
            b.setObjectName("ligneInfo")
            b.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.g_identite.addWidget(a, n // 2, (n % 2) * 2)
            self.g_identite.addWidget(b, n // 2, (n % 2) * 2 + 1)
        verrous = el.champs_verrouilles(self.f.conn, eleve_id)
        self.verrous.setText("معدّل يدوياً (لا يمحوه الاستيراد من مسار): " + "، ".join(sorted(verrous))
                             if verrous else "")
        lignes = []
        for p in el.parcours(self.f.conn, eleve_id):
            t = f"{p['annee']} · {p['classe'] or '—'} · {tx.niveau_ar(p['niveau']) if p['niveau'] in tx.NIVEAUX else '—'} · {el.STATUTS.get(p['statut'], '')}"
            if p["date_sortie"]:
                t += f" بتاريخ {tx.date_chiffres(p['date_sortie'])}"
            if p["etab_destination"]:
                t += f" نحو {p['etab_destination']}"
            if p["etab_origine"]:
                t += f" من {p['etab_origine']}"
            lignes.append("•  " + t)
        self.l_parcours.setText("\n".join(lignes) or "لا مسار مسجل بعد.")
        docs = el.documents(self.f.conn, eleve_id)
        self.docs.setRowCount(len(docs))
        for i, d in enumerate(docs):
            self.docs.setItem(i, 0, cellule(d["titre"], d["fichier_archive"]))
            self.docs.setItem(i, 1, cellule(d["date_generation"][:16]))
            self.docs.setItem(i, 2, cellule("فتح ↵"))
        # أولياء الأمور
        vu.vider(self.g_parents)
        fp = pa.fiche(self.f.conn, eleve_id)
        for role, lib in pa.ROLES.items():
            c = vu.CarteSection(lib, "من «أولياء الأمور» أو من ملف مسار", "personnes",
                                {"tuteur": vu.INDIGO, "pere": "#0284C7", "mere": "#DB2777"}[role])
            d = fp.get(role)
            if d and any(d.get(k) for k in pa.CHAMPS):
                for k in ("prenom_ar", "nom_ar", "telephone", "cin", "profession", "adresse"):
                    if d.get(k):
                        lab = QLabel(f"{pa.LIBELLES[k]}: {d[k]}")
                        lab.setObjectName("ligneInfo")
                        lab.setWordWrap(True)
                        lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
                        c.corps.addWidget(lab)
            else:
                c.corps.addWidget(vu.etat_vide("personnes", "لا معطيات مسجلة", "تُضاف من صفحة «أولياء الأمور»"))
            b = QPushButton("تعديل في صفحة أولياء الأمور")
            b.clicked.connect(self.ouvrir_parents)
            c.corps.addWidget(b, 0, Qt.AlignLeft)
            c.corps.addStretch()
            self.g_parents.addWidget(c, 1)
        self.c_fiche.show()

    def choisir_onglet(self, k: int) -> None:
        self.pile_vue.setCurrentIndex(k)
        for n, b in enumerate(self.onglets_vue):
            b.setChecked(n == k)

    def _ouvrir_fichier(self, item) -> None:
        if item is None:
            return
        try:
            bureautique.ouvrir(self.f.dossier.racine / item.data(Qt.UserRole))
        except OSError as e:
            message(self.message, f"تعذر فتح الملف: {e}", True)

    def nouvelle_observation(self):
        """ملاحظة سلوكية جديدة لهذا التلميذ: نافذة «تتبع السلوك» مباشرة."""
        if not self.eleve_id:
            return None
        self.fiche.hide()
        self.f.aller_a("تتبع السلوك")
        pc = self.f.page_comportement
        pc.afficher(self.eleve_id)
        return pc.ouvrir_nouvelle()

    def ouvrir_suivi(self) -> None:
        if not self.eleve_id:
            return
        self.fiche.hide()
        self.f.aller_a("بطاقة التلميذ")
        self.f.page_fiche_eleve.charger(self.eleve_id)

    def ouvrir_parents(self) -> None:
        if not self.eleve_id:
            return
        self.fiche.hide()
        self.f.aller_a("أولياء الأمور")
        self.f.page_parents.charger(self.eleve_id)

    def enregistrer(self) -> list[str] | None:
        try:
            valeurs = {"nom_ar": self.c_nom_ar.text(), "prenom_ar": self.c_prenom_ar.text(),
                       "nom_fr": self.c_nom_fr.text(), "prenom_fr": self.c_prenom_fr.text(),
                       "sexe": "F" if self.r_f.isChecked() else "M", "date_naissance": self.c_date.iso(),
                       "lieu_ar": self.c_lieu_ar.text(), "lieu_fr": self.c_lieu_fr.text()}
            changes = el.modifier(self.f.conn, self.eleve_id, valeurs)
        except ValueError as e:
            message(self.message, str(e) or "تاريخ غير صحيح.", True)
            return None
        message(self.message, "حُفظت التعديلات." if changes else "لا تغيير.")
        self.rafraichir()
        return changes

    # ---------- الوثائق ----------

    def _resultat(self, doc) -> None:
        self.compter_documents()
        message(self.message, f"وُلّدت الوثيقة وحُفظت في الأرشيف: \u2066{doc.chemin.name}\u2069")
        try:
            bureautique.ouvrir(doc.chemin)
        except OSError as e:
            message(self.message, f"وُلّدت الوثيقة لكن تعذر فتحها: {e}", True)
        self.afficher(self.eleve_id) if self.eleve_id else None

    def dialogue_vacances(self) -> None:
        try:
            vac = cal.vacances(self.f.conn)
        except cal.ErreurCalendrier:
            vac = []
        d = DialogueVacances(self.titre.text(), self, vac)
        if d.exec() == QDialog.Accepted:
            self.vacances(*d.valeurs())

    def vacances(self, du: date, au: date, le: date | None = None):
        try:
            doc = el.generer_attestation_vacances(self.f.conn, self.f.dossier, self.eleve_id, du, au, le)
        except (el.ErreurEleve, dc.ErreurDocument) as e:
            message(self.message, str(e), True)
            return None
        self._resultat(doc)
        return doc

    def visite(self):
        try:
            doc = el.generer_visite_medicale(self.f.conn, self.f.dossier, self.eleve_id)
        except (el.ErreurEleve, dc.ErreurDocument) as e:
            message(self.message, str(e), True)
            return None
        self._resultat(doc)
        return doc

    def dialogue_convocation(self, ids: list[int] | None = None) -> "DialogueConvocation | None":
        ids = ids if ids else self.ids_selectionnes()
        if not ids:
            message(self.message, "حدد تلميذاً واحداً على الأقل.", True)
            return None
        self.dialogue_conv = DialogueConvocation(self, ids)
        self.dialogue_conv.ouvrir()
        return self.dialogue_conv

    def convocations(self, ids: list[int] | None = None, options: dict | None = None):
        ids = ids if ids else self.ids_selectionnes()
        try:
            docs = el.generer_convocations(self.f.conn, self.f.dossier, ids, options)
        except (el.ErreurEleve, dc.ErreurDocument) as e:
            message(self.message, str(e), True)
            return None
        self._resultat(docs[0])
        return docs

    def dialogue_statut(self) -> None:
        d = DialogueStatut(self.titre.text(), self)
        if d.exec() == QDialog.Accepted:
            try:
                le = d.le.iso()
            except ValueError:
                message(self.message, "التاريخ غير صحيح.", True)
                return
            self.statut(d.statut.currentData(), le, d.etab.text(), d.motif.text())

    def statut(self, code: str, le: str, etab: str = "", motif: str = "") -> bool:
        try:
            el.changer_statut(self.f.conn, self.eleve_id, code, le, etab, motif)
        except el.ErreurEleve as e:
            message(self.message, str(e), True)
            return False
        message(self.message, f"سُجّلت الوضعية: {el.STATUTS[code]}.")
        self.rafraichir()
        return True

    def _ouvrir_doc(self, ligne: int, _col: int) -> None:
        rel = self.docs.item(ligne, 0).data(Qt.UserRole)
        try:
            bureautique.ouvrir(self.f.dossier.racine / rel)
        except OSError as e:
            message(self.message, f"تعذر فتح الملف: {e}", True)
