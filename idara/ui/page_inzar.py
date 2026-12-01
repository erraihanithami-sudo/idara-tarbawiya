"""صفحة «الإنذار المبكر للهدر المدرسي» (طلب المدير 2026-12-01، فكرة من Le Gestionnaire 1.9.8 ومبرمجة بطريقتنا)
بمظهر بطاقة التلميذ: بطاقات الأعداد، ثم لائحة التلاميذ المهددين بإشاراتهم. غياب التلميذ يُسجَّل في نافذة منبثقة."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout, QWidget)

from idara.services import absences as ab
from idara.services import bureautique
from idara.services import inzar
from idara.ui import vue_eleve as vu
from idara.ui.formulaires import etiquette
from idara.ui.page_pedagogie import _page
from idara.ui.page_tanzim import STYLE_ISNAD, tuile_chiffre
from idara.ui.saisie import cellule, message, tableau
from idara.ui.vitrine import FenetreFiche, bouton_couleur

COULEURS = {"eleve": "#E11D48", "moyen": "#D97706", "suivi": "#0284C7"}


class PageInzar(QWidget):
    def __init__(self, fenetre):
        super().__init__()
        self.f = fenetre
        self.eid: int | None = None
        racine, self.message = _page(
            "الإنذار المبكر للهدر المدرسي",
            "التلاميذ المهددون بالانقطاع حسب الغياب والتأخر الدراسي والتكرار والسلوك ونتائج الرائز. "
            "تنبيه للمدير وليس حكماً على التلميذ.")
        self.setLayout(racine)
        corps = QWidget()
        corps.setObjectName("vueEleve")
        corps.setAttribute(Qt.WA_StyledBackground, True)
        corps.setStyleSheet(vu.STYLE + STYLE_ISNAD + "QWidget#vueEleve { background: transparent; }")
        v = QVBoxLayout(corps)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(16)

        g = QGridLayout()
        g.setSpacing(14)
        self.chiffres = {}
        for n, (k, lib) in enumerate((("eleve", "خطر مرتفع"), ("moyen", "خطر متوسط"), ("suivi", "للمتابعة"),
                                      ("absences", "تلاميذ سُجّل غيابهم"))):
            t, val = tuile_chiffre(lib)
            self.chiffres[k] = val
            g.addWidget(t, 0, n)
        v.addLayout(g)

        ba = QFrame()
        ba.setObjectName("barreActions")
        hb = QHBoxLayout(ba)
        hb.setContentsMargins(20, 12, 20, 12)
        hb.setSpacing(10)
        t = QLabel("إجراءات سريعة")
        t.setObjectName("titreActions")
        hb.addWidget(t)
        self.b_absence = bouton_couleur("تسجيل غياب تلميذ", vu.INDIGO, "absent", "أيام غياب التلميذ في شهر")
        self.b_absence.clicked.connect(lambda: self.ouvrir_absence())
        self.b_convoc = bouton_couleur("استدعاء الولي", "#D97706", "envoyer", "استدعاء ولي التلميذ المحدد")
        self.b_convoc.clicked.connect(lambda: self.convoquer())
        self.b_fiche = bouton_couleur("بطاقة التلميذ", "#0284C7", "apercu")
        self.b_fiche.clicked.connect(lambda: self.ouvrir_fiche())
        self.b_liste = bouton_couleur("طباعة اللائحة", "#1E293B", "imprimer",
                                      "لائحة التلاميذ في خطر مرتفع ومتوسط (Word)")
        self.b_liste.clicked.connect(lambda: self.generer())
        for b in (self.b_absence, self.b_convoc, self.b_fiche, self.b_liste):
            hb.addWidget(b)
        hb.addStretch()
        self.filtre = QComboBox()
        self.filtre.addItem("كل الدرجات", None)
        for k, lib in inzar.NIVEAUX_RISQUE.items():
            self.filtre.addItem(lib, k)
        self.filtre.currentIndexChanged.connect(lambda _: self.rafraichir())
        hb.addWidget(self.filtre)
        v.addWidget(ba)

        self.c_liste = vu.CarteSection(
            "التلاميذ المهددون بالانقطاع",
            f"الغياب ({inzar.SEUIL_MOIS} أيام في شهر أو {inzar.SEUIL_CUMUL} في السنة) بنقطتين، وكل إشارة أخرى "
            "بنقطة: 3 فأكثر خطر مرتفع", "rappel", "#E11D48")
        self.badge = vu.badge("0", "#E11D48")
        self.c_liste.ajouter_droite(self.badge)
        self.t = tableau(["الاسم الكامل", "القسم", "درجة الخطر", "النقط", "الإشارات"], etirer=4)
        self.t.setMinimumHeight(320)
        self.t.itemSelectionChanged.connect(self._choisir)
        self.t.cellDoubleClicked.connect(lambda *_: self.ouvrir_fiche())
        self.c_liste.corps.addWidget(self.t)
        self.v_liste = vu.etat_vide("valider", "لا تلميذ تظهر عليه إشارات الانقطاع",
                                    "سجّل غياب التلاميذ من زر «تسجيل غياب تلميذ» لتكتمل الصورة")
        self.c_liste.corps.addWidget(self.v_liste)
        v.addWidget(self.c_liste)
        aide = QLabel("الإشارات من معطيات البرنامج: أيام الغياب المسجلة هنا، وتاريخ الازدياد والمستوى (سنتان فأكثر "
                      "فوق السن النظامي)، والتكرار (نفس المستوى في السنة السابقة)، وملاحظات السلوك (اثنتان فأكثر)، "
                      "ونتائج الرائز (دون المتوقع في مادتين).")
        aide.setWordWrap(True)
        aide.setObjectName("etiquette")
        v.addWidget(aide)
        racine.addWidget(corps)
        racine.addStretch()
        self._construire_fiche()
        self.rafraichir()

    # ---------- النافذة المنبثقة ----------

    def _construire_fiche(self) -> None:
        w = QWidget()
        g = QGridLayout(w)
        g.setHorizontalSpacing(16)
        self.a_eleve = QComboBox()
        self.a_eleve.setEditable(True)
        self.a_eleve.setInsertPolicy(QComboBox.NoInsert)
        self.a_eleve.lineEdit().setPlaceholderText("اكتب جزءاً من الاسم")
        self.a_mois = QComboBox()
        self.a_jours = QDoubleSpinBox()
        self.a_jours.setRange(0, 31)
        self.a_jours.setDecimals(1)
        self.a_jours.setSingleStep(0.5)
        g.addWidget(etiquette("التلميذ(ة) *", self.a_eleve), 0, 0, 1, 2)
        g.addWidget(self.a_eleve, 1, 0, 1, 2)
        for k, (lib, x) in enumerate((("الشهر *", self.a_mois), ("أيام الغياب *", self.a_jours))):
            g.addWidget(etiquette(lib, x), 2, k)
            g.addWidget(x, 3, k)
        self.a_deja = QLabel()
        self.a_deja.setObjectName("etiquette")
        self.a_deja.setWordWrap(True)
        g.addWidget(self.a_deja, 4, 0, 1, 2)
        l = QLabel("صفر يحذف غياب هذا الشهر. نصف يوم = 0.5.")
        l.setObjectName("etiquette")
        g.addWidget(l, 5, 0, 1, 2)
        self.msg_fiche = QLabel()
        self.msg_fiche.setWordWrap(True)
        self.msg_fiche.hide()
        g.addWidget(self.msg_fiche, 6, 0, 1, 2)
        b = QPushButton("حفظ")
        b.setObjectName("principal")
        b.clicked.connect(lambda: self.enregistrer())
        g.addWidget(b, 7, 0, 1, 2, Qt.AlignLeft)
        self.a_eleve.currentIndexChanged.connect(lambda _: self._maj_deja())
        self.a_mois.currentIndexChanged.connect(lambda _: self._maj_deja())
        self.fiche = FenetreFiche(self, "تسجيل غياب تلميذ", "أيام الغياب في الشهر، تغذي الإنذار المبكر.", w, 640)

    def _maj_deja(self) -> None:
        eid = self.a_eleve.currentData()
        if eid is None:
            self.a_deja.setText("")
            return
        ls = inzar.absences(self.f.conn, eid)
        d = dict(ls)
        m = self.a_mois.currentData()
        if m in d:
            self.a_jours.setValue(d[m])
        self.a_deja.setText("المسجل هذه السنة: " + ("، ".join(f"{ab.libelle_mois(k)}: {j:g}" for k, j in ls)
                                                       if ls else "لا شيء"))

    def ouvrir_absence(self, eleve_id: int | None = None) -> FenetreFiche:
        conn = self.f.conn
        self.a_eleve.blockSignals(True)
        self.a_eleve.clear()
        self.a_eleve.addItem("", None)
        for r in conn.execute(
                "SELECT e.id, e.prenom_ar || ' ' || e.nom_ar AS nom, c.code FROM inscription i "
                "JOIN eleve e ON e.id=i.eleve_id LEFT JOIN classe c ON c.id=i.classe_id "
                "JOIN annee_scolaire a ON a.id=i.annee_id AND a.est_courante=1 "
                "WHERE i.statut IN ('inscrit','arrive') ORDER BY c.code, e.nom_ar, e.prenom_ar"):
            self.a_eleve.addItem(f"{r['nom']} · {r['code'] or 'دون قسم'}", r["id"])
        comp = self.a_eleve.completer()
        comp.setFilterMode(Qt.MatchContains)
        comp.setCompletionMode(comp.CompletionMode.PopupCompletion)
        self.a_eleve.blockSignals(False)
        self.a_mois.blockSignals(True)
        self.a_mois.clear()
        for m, lib in ab.mois_de_l_annee(conn):
            self.a_mois.addItem(lib, m)
        from datetime import date
        i = self.a_mois.findData(f"{date.today():%Y-%m}")
        self.a_mois.setCurrentIndex(max(0, i))
        self.a_mois.blockSignals(False)
        self.a_jours.setValue(0)
        cible = eleve_id if eleve_id is not None else self.eid
        if cible is not None:
            self.a_eleve.setCurrentIndex(max(0, self.a_eleve.findData(cible)))
        self._maj_deja()
        self.msg_fiche.hide()
        self.fiche.ouvrir()
        return self.fiche

    def enregistrer(self) -> bool:
        eid = self.a_eleve.currentData() if self.a_eleve.findText(self.a_eleve.currentText()) >= 0 else None
        if eid is None:
            message(self.msg_fiche, "اختر التلميذ(ة) من اللائحة.", True)
            return False
        try:
            inzar.enregistrer_absence(self.f.conn, eid, self.a_mois.currentData() or "", self.a_jours.value())
        except inzar.ErreurInzar as x:
            message(self.msg_fiche, str(x), True)
            return False
        self.fiche.hide()
        self.eid = eid
        self.rafraichir()
        message(self.message, f"سُجّل غياب {self.a_eleve.currentText().split(' · ')[0]} لشهر "
                              f"{self.a_mois.currentText()}.")
        return True

    # ---------- الإجراءات ----------

    def _verifier(self) -> bool:
        if self.eid is None:
            message(self.message, "حدد تلميذاً من اللائحة أولاً.", True)
            return False
        return True

    def convoquer(self):
        if not self._verifier():
            return None
        eid = self.eid
        self.f.aller_a("التلاميذ")
        return self.f.page_eleves.dialogue_convocation([eid])

    def ouvrir_fiche(self):
        if not self._verifier():
            return None
        eid = self.eid
        self.f.aller_a("التلاميذ")
        return self.f.page_eleves.ouvrir_fiche(eid)

    def generer(self):
        try:
            chemin = inzar.generer_liste(self.f.conn, self.f.dossier)
        except inzar.ErreurInzar as x:
            message(self.message, str(x), True)
            return None
        message(self.message, f"وُلّدت اللائحة: {chemin.name}")
        try:
            bureautique.ouvrir(chemin)
        except OSError:
            pass
        return chemin

    # ---------- العرض ----------

    def _choisir(self) -> None:
        r = self.t.currentRow()
        if r >= 0 and self.t.item(r, 0) is not None:
            self.eid = self.t.item(r, 0).data(Qt.UserRole)

    def rafraichir(self) -> None:
        try:
            ls = inzar.analyser(self.f.conn)
            res = inzar.resume(self.f.conn)
        except inzar.ErreurInzar as x:
            message(self.message, str(x), True)
            ls, res = [], {}
        for k, val in self.chiffres.items():
            val.setText(str(res.get(k, 0)))
        f = self.filtre.currentData()
        ls = [x for x in ls if f is None or x.niveau == f]
        self.badge.setText(f"{len(ls)} تلميذ(ة)")
        self.t.setRowCount(len(ls))
        for i, x in enumerate(ls):
            self.t.setItem(i, 0, cellule(x.nom, x.eleve_id))
            self.t.setItem(i, 1, cellule(x.classe))
            it = cellule(inzar.NIVEAUX_RISQUE[x.niveau])
            it.setForeground(QBrush(QColor(COULEURS[x.niveau])))
            f2 = it.font()
            f2.setBold(True)
            it.setFont(f2)
            self.t.setItem(i, 2, it)
            self.t.setItem(i, 3, cellule(str(x.score)))
            self.t.setItem(i, 4, cellule("؛ ".join(s.texte for s in x.signaux)))
        self.t.setVisible(bool(ls))
        self.v_liste.setVisible(not ls)
