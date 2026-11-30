"""صفحة «إعارة الوسائل التعليمية والتجهيزات» (طلب المدير 2026-11-30) بمظهر بطاقة التلميذ والأستاذ:
بطاقات الأعداد، ثم بطاقة «المعارة حالياً» وبطاقة «سجل الإرجاع». الإضافة والإرجاع والتعديل في نوافذ منبثقة."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QSpinBox, QVBoxLayout, QWidget)

from idara.services import bureautique
from idara.services import emprunts as em
from idara.services import textes as tx
from idara.ui import vue_eleve as vu
from idara.ui.formulaires import etiquette
from idara.ui.page_pedagogie import _page
from idara.ui.page_tanzim import STYLE_ISNAD, tuile_chiffre
from idara.ui.saisie import ChampDate, cellule, message, tableau
from idara.ui.vitrine import FenetreFiche, bouton_couleur

COULEURS_ETAT = {"جيدة": "#059669", "مقبولة": "#0284C7", "تحتاج صيانة": "#D97706", "معطلة": "#E11D48"}


def _etat(texte: str):
    it = cellule(texte)
    if texte in COULEURS_ETAT:
        from PySide6.QtGui import QBrush, QColor
        it.setForeground(QBrush(QColor(COULEURS_ETAT[texte])))
    return it


class PageEmprunts(QWidget):
    def __init__(self, fenetre):
        super().__init__()
        self.f = fenetre
        self.eid: int | None = None
        racine, self.message = _page(
            "إعارة الوسائل التعليمية والتجهيزات",
            "سجل إعارة الوسائل للأساتذة: الوسيلة، الأستاذ(ة)، تاريخ الاستعارة والحالة عندها، ثم تاريخ الإرجاع والحالة "
            "عنده.")
        self.setLayout(racine)
        corps = QWidget()
        corps.setObjectName("vueEleve")
        corps.setAttribute(Qt.WA_StyledBackground, True)
        corps.setStyleSheet(vu.STYLE + STYLE_ISNAD + "QWidget#vueEleve { background: transparent; }")
        v = QVBoxLayout(corps)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(16)

        # بطاقات الأعداد
        g = QGridLayout()
        g.setSpacing(14)
        self.chiffres = {}
        for n, (k, lib) in enumerate((("en_cours", "معارة حالياً"), ("emprunteurs", "الأساتذة المستعيرون"),
                                      ("rendus", "أُرجعت"), ("degrades", "أُرجعت بحالة أسوأ"))):
            t, val = tuile_chiffre(lib)
            self.chiffres[k] = val
            g.addWidget(t, 0, n)
        v.addLayout(g)

        # شريط الإجراءات
        ba = QFrame()
        ba.setObjectName("barreActions")
        hb = QHBoxLayout(ba)
        hb.setContentsMargins(20, 12, 20, 12)
        hb.setSpacing(10)
        t = QLabel("إجراءات سريعة")
        t.setObjectName("titreActions")
        hb.addWidget(t)
        self.b_nouveau = bouton_couleur("إضافة استعارة", vu.INDIGO, "ajouter", "تسجيل استعارة وسيلة أو تجهيز")
        self.b_nouveau.clicked.connect(lambda: self.ouvrir_nouveau())
        self.b_retour = bouton_couleur("تسجيل الإرجاع", "#059669", "valider", "إرجاع الوسيلة المحددة")
        self.b_retour.clicked.connect(lambda: self.ouvrir_retour())
        self.b_modifier = bouton_couleur("تعديل", "#0284C7", "modifier")
        self.b_modifier.clicked.connect(lambda: self.ouvrir_modifier())
        self.b_supprimer = bouton_couleur("حذف", "#E11D48", "annuler")
        self.b_supprimer.clicked.connect(lambda: self.supprimer())
        self.b_registre = bouton_couleur("طباعة السجل", "#1E293B", "imprimer", "سجل الإعارة كاملاً (Word)")
        self.b_registre.clicked.connect(lambda: self.generer())
        for b in (self.b_nouveau, self.b_retour, self.b_modifier, self.b_supprimer, self.b_registre):
            hb.addWidget(b)
        hb.addStretch()
        self.recherche = QLineEdit()
        self.recherche.setPlaceholderText("بحث: الوسيلة أو الأستاذ(ة)")
        self.recherche.setClearButtonEnabled(True)
        self.recherche.setMinimumWidth(240)
        self.recherche.textChanged.connect(lambda _: self.rafraichir())
        hb.addWidget(self.recherche)
        v.addWidget(ba)

        # المعارة حالياً
        self.c_cours = vu.CarteSection("الوسائل المعارة حالياً", "ما لم يُسجَّل إرجاعه بعد، مع مدة الاستعارة",
                                       "envoyer", vu.INDIGO)
        self.badge_cours = vu.badge("0 معارة", vu.INDIGO)
        self.c_cours.ajouter_droite(self.badge_cours)
        self.t_cours = tableau(["الوسيلة أو التجهيز", "العدد", "الأستاذ(ة)", "تاريخ الاستعارة", "الحالة عند الاستعارة",
                                "المدة", "ملاحظات"], etirer=0)
        self.t_cours.setMinimumHeight(220)
        self.t_cours.itemSelectionChanged.connect(lambda: self._choisir(self.t_cours))
        self.t_cours.cellDoubleClicked.connect(lambda *_: self.ouvrir_retour())
        self.c_cours.corps.addWidget(self.t_cours)
        self.v_cours = vu.etat_vide("valider", "لا توجد وسائل معارة حالياً",
                                    "تُسجَّل الاستعارة من زر «إضافة استعارة»")
        self.c_cours.corps.addWidget(self.v_cours)
        v.addWidget(self.c_cours)

        # سجل الإرجاع
        self.c_rendus = vu.CarteSection("سجل الإرجاع", "الوسائل المُرجعة: الحالة عند الاستعارة وعند الإرجاع",
                                        "calendrier", "#059669")
        self.badge_rendus = vu.badge("0 مُرجعة", "#059669")
        self.c_rendus.ajouter_droite(self.badge_rendus)
        self.t_rendus = tableau(["الوسيلة أو التجهيز", "العدد", "الأستاذ(ة)", "تاريخ الاستعارة", "الحالة عند الاستعارة",
                                 "تاريخ الإرجاع", "الحالة عند الإرجاع", "ملاحظات"], etirer=0)
        self.t_rendus.setMinimumHeight(200)
        self.t_rendus.itemSelectionChanged.connect(lambda: self._choisir(self.t_rendus))
        self.t_rendus.cellDoubleClicked.connect(lambda *_: self.ouvrir_modifier())
        self.c_rendus.corps.addWidget(self.t_rendus)
        self.v_rendus = vu.etat_vide("calendrier", "لا إرجاع مسجل بعد", "يظهر هنا كل إرجاع مع حالة الوسيلة")
        self.c_rendus.corps.addWidget(self.v_rendus)
        v.addWidget(self.c_rendus)
        racine.addWidget(corps)
        racine.addStretch()

        self._construire_fiches()
        self.rafraichir()

    # ---------- النوافذ المنبثقة ----------

    def _construire_fiches(self) -> None:
        w = QWidget()
        g = QGridLayout(w)
        g.setHorizontalSpacing(16)
        self.c_materiel = QComboBox()
        self.c_materiel.setEditable(True)
        self.c_materiel.lineEdit().setPlaceholderText("من سجل الجرد أو بالكتابة")
        self.c_quantite = QSpinBox()
        self.c_quantite.setRange(1, 1000)
        self.c_emprunteur = QComboBox()
        self.c_emprunteur.setEditable(True)
        self.c_date = ChampDate()
        self.c_etat = QComboBox()
        self.c_etat.addItems(em.ETATS)
        self.c_date_retour = ChampDate()
        self.c_etat_retour = QComboBox()
        self.c_etat_retour.addItems([""] + list(em.ETATS))
        self.c_remarques = QLineEdit()
        champs = [("الوسيلة أو التجهيز *", self.c_materiel), ("العدد", self.c_quantite),
                  ("الأستاذ(ة) المستعير(ة) *", self.c_emprunteur), ("تاريخ الاستعارة *", self.c_date),
                  ("الحالة عند الاستعارة *", self.c_etat), ("ملاحظات", self.c_remarques),
                  ("تاريخ الإرجاع", self.c_date_retour), ("الحالة عند الإرجاع", self.c_etat_retour)]
        for k, (lib, x) in enumerate(champs):
            g.addWidget(etiquette(lib, x), (k // 2) * 2, k % 2)
            g.addWidget(x, (k // 2) * 2 + 1, k % 2)
        self.l_retour_aide = QLabel("يُملأ الإرجاع هنا عند التعديل فقط؛ وإلا فمن زر «تسجيل الإرجاع».")
        self.l_retour_aide.setObjectName("etiquette")
        g.addWidget(self.l_retour_aide, 8, 0, 1, 2)
        self.msg_fiche = QLabel()
        self.msg_fiche.setWordWrap(True)
        self.msg_fiche.hide()
        g.addWidget(self.msg_fiche, 9, 0, 1, 2)
        b = QPushButton("حفظ")
        b.setObjectName("principal")
        b.clicked.connect(lambda: self.enregistrer())
        g.addWidget(b, 10, 0, 1, 2, Qt.AlignLeft)
        self.fiche = FenetreFiche(self, "استعارة جديدة", "الوسيلة والأستاذ(ة) وتاريخ الاستعارة والحالة عندها.", w, 760)

        w2 = QWidget()
        g2 = QGridLayout(w2)
        g2.setHorizontalSpacing(16)
        self.l_retour = QLabel()
        self.l_retour.setObjectName("ligneInfo")
        self.l_retour.setWordWrap(True)
        g2.addWidget(self.l_retour, 0, 0, 1, 2)
        self.r_date = ChampDate()
        self.r_etat = QComboBox()
        self.r_etat.addItems(em.ETATS)
        self.r_remarques = QLineEdit()
        for k, (lib, x) in enumerate((("تاريخ الإرجاع *", self.r_date), ("الحالة عند الإرجاع *", self.r_etat))):
            g2.addWidget(etiquette(lib, x), 1, k)
            g2.addWidget(x, 2, k)
        g2.addWidget(etiquette("ملاحظات الإرجاع", self.r_remarques), 3, 0, 1, 2)
        g2.addWidget(self.r_remarques, 4, 0, 1, 2)
        self.msg_retour = QLabel()
        self.msg_retour.setWordWrap(True)
        self.msg_retour.hide()
        g2.addWidget(self.msg_retour, 5, 0, 1, 2)
        b = bouton_couleur("تسجيل الإرجاع", "#059669", "valider")
        b.clicked.connect(lambda: self.retourner())
        g2.addWidget(b, 6, 0, 1, 2, Qt.AlignLeft)
        self.fiche_retour = FenetreFiche(self, "تسجيل الإرجاع", "تاريخ الإرجاع والحالة عنده.", w2, 640)

    def _remplir_listes(self) -> None:
        self.c_materiel.clear()
        self.c_materiel.addItem("", None)
        for nom, aid in em.materiels_proposes(self.f.conn):
            self.c_materiel.addItem(nom, aid)
        self.c_emprunteur.clear()
        self.c_emprunteur.addItem("", None)
        for nom, pid in em.emprunteurs_proposes(self.f.conn):
            self.c_emprunteur.addItem(nom, pid)

    def ouvrir_nouveau(self) -> FenetreFiche:
        self.eid = None
        self._remplir_listes()
        self.c_quantite.setValue(1)
        self.c_date.definir(date.today().isoformat())
        self.c_etat.setCurrentIndex(0)
        self.c_remarques.clear()
        self.c_date_retour.definir(None)
        self.c_etat_retour.setCurrentIndex(0)
        for x in (self.c_date_retour, self.c_etat_retour, self.l_retour_aide):
            x.setEnabled(False)
        self.msg_fiche.hide()
        self.fiche.definir_titre("استعارة جديدة")
        self.fiche.ouvrir()
        return self.fiche

    def ouvrir_modifier(self) -> FenetreFiche | None:
        if self.eid is None:
            message(self.message, "حدد استعارة من الجدول أولاً.", True)
            return None
        e = em.lire(self.f.conn, self.eid)
        self._remplir_listes()
        self.c_materiel.setCurrentText(e.materiel)
        self.c_quantite.setValue(e.quantite)
        self.c_emprunteur.setCurrentText(e.emprunteur)
        self.c_date.definir(e.date_emprunt)
        self.c_etat.setCurrentText(e.etat_emprunt)
        self.c_remarques.setText(e.remarques)
        self.c_date_retour.definir(e.date_retour or None)
        self.c_etat_retour.setCurrentText(e.etat_retour)
        for x in (self.c_date_retour, self.c_etat_retour, self.l_retour_aide):
            x.setEnabled(True)
        self.msg_fiche.hide()
        self.fiche.definir_titre(f"تعديل الاستعارة: {e.materiel}")
        self.fiche.ouvrir()
        return self.fiche

    def enregistrer(self) -> int | None:
        conn = self.f.conn
        nom_m = self.c_materiel.currentText()
        aid = self.c_materiel.currentData() if self.c_materiel.findText(nom_m) >= 0 else None
        nom_p = self.c_emprunteur.currentText()
        pid = self.c_emprunteur.currentData() if self.c_emprunteur.findText(nom_p) >= 0 else None
        try:
            e = em.Emprunt(materiel=nom_m, emprunteur=nom_p, date_emprunt=self.c_date.iso(),
                           etat_emprunt=self.c_etat.currentText(), quantite=self.c_quantite.value(),
                           personnel_id=pid, inventaire_id=aid, remarques=self.c_remarques.text(), id=self.eid)
            if self.eid is not None:
                e.date_retour, e.etat_retour = self.c_date_retour.iso(), self.c_etat_retour.currentText()
            eid = em.enregistrer(conn, e)
        except (em.ErreurEmprunt, ValueError) as x:
            message(self.msg_fiche, str(x), True)
            return None
        self.fiche.hide()
        self.eid = eid
        self.rafraichir()
        message(self.message, f"سُجّلت استعارة «{e.materiel}» من طرف {e.emprunteur}.")
        return eid

    def ouvrir_retour(self) -> FenetreFiche | None:
        if self.eid is None:
            message(self.message, "حدد وسيلة معارة من الجدول أولاً.", True)
            return None
        e = em.lire(self.f.conn, self.eid)
        if not e.en_cours:
            message(self.message, "سُجّل إرجاع هذه الوسيلة من قبل: استعمل «تعديل» لتصحيحه.", True)
            return None
        self.l_retour.setText(f"{e.materiel} ({e.quantite}) · {e.emprunteur} · منذ {tx.date_chiffres(e.date_emprunt)}"
                              f" · الحالة عند الاستعارة: {e.etat_emprunt}")
        self.r_date.definir(date.today().isoformat())
        self.r_etat.setCurrentText(e.etat_emprunt)
        self.r_remarques.clear()
        self.msg_retour.hide()
        self.fiche_retour.ouvrir()
        return self.fiche_retour

    def retourner(self) -> bool:
        try:
            em.retourner(self.f.conn, self.eid, self.r_date.iso(), self.r_etat.currentText(), self.r_remarques.text())
        except (em.ErreurEmprunt, ValueError) as x:
            message(self.msg_retour, str(x), True)
            return False
        self.fiche_retour.hide()
        e = em.lire(self.f.conn, self.eid)
        self.rafraichir()
        message(self.message, f"سُجّل إرجاع «{e.materiel}»" + (": حالته أسوأ مما كانت عند الاستعارة." if e.degrade
                                                               else "."), e.degrade)
        return True

    def supprimer(self, confirmer: bool = True) -> bool:
        if self.eid is None:
            message(self.message, "حدد استعارة من الجدول أولاً.", True)
            return False
        e = em.lire(self.f.conn, self.eid)
        if confirmer and QMessageBox.question(self, "حذف", f"حذف استعارة «{e.materiel}» من السجل نهائياً؟") \
                != QMessageBox.Yes:
            return False
        em.supprimer(self.f.conn, self.eid)
        self.eid = None
        self.rafraichir()
        message(self.message, "حُذفت الاستعارة من السجل.")
        return True

    def generer(self):
        try:
            chemin = em.generer_registre(self.f.conn, self.f.dossier)
        except em.ErreurEmprunt as x:
            message(self.message, str(x), True)
            return None
        message(self.message, f"وُلّد سجل الإعارة: {chemin.name}")
        try:
            bureautique.ouvrir(chemin)
        except OSError:
            pass
        return chemin

    # ---------- العرض ----------

    def _choisir(self, t) -> None:
        r = t.currentRow()
        if r >= 0 and t.item(r, 0) is not None:
            self.eid = t.item(r, 0).data(Qt.UserRole)
            autre = self.t_rendus if t is self.t_cours else self.t_cours
            autre.blockSignals(True)
            autre.clearSelection()
            autre.blockSignals(False)

    def rafraichir(self) -> None:
        conn = self.f.conn
        for k, n in em.resume(conn).items():
            self.chiffres[k].setText(str(n))
        txt = self.recherche.text()
        cours = em.lister(conn, "en_cours", txt)
        rendus = em.lister(conn, "rendus", txt)
        self.badge_cours.setText(f"{len(cours)} معارة")
        self.badge_rendus.setText(f"{len(rendus)} مُرجعة")
        self.t_cours.setRowCount(len(cours))
        for i, e in enumerate(cours):
            j = e.jours()
            vals = [e.materiel, str(e.quantite), e.emprunteur, tx.date_chiffres(e.date_emprunt)]
            for k, x in enumerate(vals):
                self.t_cours.setItem(i, k, cellule(x, e.id) if k == 0 else cellule(x))
            self.t_cours.setItem(i, 4, _etat(e.etat_emprunt))
            self.t_cours.setItem(i, 5, cellule("اليوم" if j == 0 else f"{j} يوماً"))
            self.t_cours.setItem(i, 6, cellule(e.remarques))
        self.t_rendus.setRowCount(len(rendus))
        for i, e in enumerate(rendus):
            vals = [e.materiel, str(e.quantite), e.emprunteur, tx.date_chiffres(e.date_emprunt)]
            for k, x in enumerate(vals):
                self.t_rendus.setItem(i, k, cellule(x, e.id) if k == 0 else cellule(x))
            self.t_rendus.setItem(i, 4, _etat(e.etat_emprunt))
            self.t_rendus.setItem(i, 5, cellule(tx.date_chiffres(e.date_retour)))
            self.t_rendus.setItem(i, 6, _etat(e.etat_retour))
            self.t_rendus.setItem(i, 7, cellule(e.remarques))
        self.t_cours.setVisible(bool(cours))
        self.v_cours.setVisible(not cours)
        self.t_rendus.setVisible(bool(rendus))
        self.v_rendus.setVisible(not rendus)
