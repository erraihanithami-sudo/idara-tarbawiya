"""محاضر الموارد البشرية (طلب المدير 2026-11-09): محضر الالتحاق بالعمل، ومحضرا الدخول والخروج مع لائحة من لم
يوقعوا."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QFormLayout, QHBoxLayout, QLabel, QPushButton, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from idara.services import bureautique
from idara.services import documents as dc
from idara.services import etablissement as etab_srv
from idara.services import personnel as rh
from idara.services import pv_rh as pv
from idara.ui.composants import bouton, carte, entete
from idara.ui.formulaires import champ
from idara.ui.page_pedagogie import _grille
from idara.ui.saisie import ChampDate, cellule, message, tableau


class PagePvRh(QWidget):
    def __init__(self, fenetre):
        super().__init__()
        self.f = fenetre
        racine = QVBoxLayout(self)
        racine.setContentsMargins(40, 32, 40, 32)
        racine.setSpacing(18)
        racine.addWidget(entete("محاضر الموارد البشرية",
                                "محضر الالتحاق بالعمل لكل موظف يلتحق بالمؤسسة، ومحضرا الدخول والخروج مع لائحة من "
                                "لم يوقعوا."))
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.hide()
        racine.addWidget(self.message)

        # ---- محضر الالتحاق ----
        c, v_carte = carte("محضر الالتحاق بالعمل")
        self.w_prise = QWidget()
        v = QVBoxLayout(self.w_prise)
        v.setContentsMargins(0, 0, 0, 0)
        self.personnel = QComboBox()
        self.cas = QComboBox()
        for i, lib in enumerate(pv.CAS, start=1):
            self.cas.addItem(lib, i)
        self.date_prise = ChampDate()
        self.date_redaction = ChampDate()
        self.reference = champ("رقم الرسالة الوزارية أو المقرر وتاريخه")
        self.ancien_lieu = champ("المؤسسة أو المديرية السابقة")
        self.lieu_naissance = champ("مكان الازدياد")
        self.mission = champ("التدريس (افتراضياً حسب ملف الموظف)")
        # بيانات ملف الموظف ظاهرة في النافذة، تُصحَّح أو تُكمَّل فتُحفظ في ملفه (طلب المدير 2026-12-03)
        self.ppr = champ("رقم التأجير")
        self.cin = champ("رقم البطاقة الوطنية")
        self.cadre = QComboBox()
        self.cadre.addItem("— اختر —", "")
        for x in rh.CADRES:
            self.cadre.addItem(x, x)
        self.date_naissance = ChampDate()
        self.adresse = champ("العنوان الشخصي")
        self.personnel.currentIndexChanged.connect(lambda _: self._charger_fiche())
        # الحقول عمودياً بترتيب أسطر المحضر، في ثلاث مجموعات (طلب المدير 2026-12-03)
        for titre, lignes in (
                ("المعني(ة) بالأمر", [("الموظف(ة) *", self.personnel), ("رقم التأجير *", self.ppr),
                                     ("ر. ب. ت. و *", self.cin), ("تاريخ الازدياد", self.date_naissance),
                                     ("مكان الازدياد", self.lieu_naissance), ("الإطار *", self.cadre),
                                     ("المهمة", self.mission), ("العنوان الشخصي", self.adresse)]),
                ("الالتحاق", [("الحالة *", self.cas), ("تاريخ الالتحاق *", self.date_prise),
                              ("مراجع الرسالة الوزارية", self.reference), ("مقر العمل السابق", self.ancien_lieu)]),
                ("التحرير", [("تاريخ التحرير", self.date_redaction)])):
            v.addWidget(_titre_groupe(titre))
            form = QFormLayout()
            form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
            form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
            form.setHorizontalSpacing(18)
            form.setVerticalSpacing(10)
            for lib, w in lignes:
                w.setMinimumHeight(38)
                l = QLabel(lib)
                l.setMinimumWidth(170)
                form.addRow(l, w)
            v.addLayout(form)
        n = QLabel("رقم التأجير والبطاقة الوطنية والإطار وتاريخ الازدياد والعنوان مأخوذة من ملف الموظف: ما تصححه "
                   "أو تكمله هنا يُحفظ في ملفه أيضاً. تاريخ التحرير افتراضياً تاريخ الالتحاق.")
        n.setObjectName("etiquette")
        n.setWordWrap(True)
        v.addWidget(n)
        b = QPushButton("حفظ وتوليد المحضر")
        b.setObjectName("principal")
        b.clicked.connect(lambda: self.enregistrer_prise())
        hb = QHBoxLayout()
        hb.addWidget(b)
        hb.addStretch()
        v.addLayout(hb)
        # توجيه المدير 2026-11-23: الإدخال في نافذة منبثقة، والصفحة للمحاضر المسجلة
        from idara.ui.vitrine import bouton_couleur, en_fenetre
        self.fiche_prise = en_fenetre(self, self.w_prise, "محضر الالتحاق بالعمل",
                                      "كل بيانات المحضر بترتيب أسطره.", 760, ("enregistrer_prise",))
        self.fiche_prise.resize(760, 900)
        h = QHBoxLayout()
        bn = bouton_couleur("محضر التحاق جديد", "#2E7D32", "ajouter")
        bn.clicked.connect(lambda: self.fiche_prise.ouvrir())
        bg = QPushButton("إعادة توليد المحدد")
        bg.clicked.connect(lambda: self.regenerer_prise())
        bs = bouton("حذف المحضر المحدد")
        bs.clicked.connect(lambda: self.supprimer_prise())
        for x in (bn, bg, bs):
            h.addWidget(x)
        h.addStretch()
        v_carte.addLayout(h)
        self.t_prises = tableau(["الموظف(ة)", "الحالة", "تاريخ الالتحاق"], etirer=0)
        self.t_prises.setMinimumHeight(200)
        v_carte.addWidget(self.t_prises)
        racine.addWidget(c)

        # ---- محضر الدخول / الخروج ----
        c, v = carte("محضر الدخول / محضر الخروج")
        self.sens = QComboBox()
        for k, lib in pv.SENS.items():
            self.sens.addItem(lib, k)
        self.concerne = QComboBox()
        for k, lib in pv.CONCERNE.items():
            self.concerne.addItem(lib, k)
        self.unite = QComboBox()
        self.l_unite = QLabel("الوحدة المدرسية")
        self.date_pv = ChampDate()
        v.addLayout(_grille([("المحضر", self.sens), ("يهم", self.concerne), ("التاريخ", self.date_pv)]))
        hu = QHBoxLayout()
        hu.addWidget(self.l_unite)
        hu.addWidget(self.unite)
        hu.addStretch()
        v.addLayout(hu)
        for cb in (self.concerne, self.unite):
            cb.currentIndexChanged.connect(lambda _: self.remplir_signataires())
        n = QLabel("أشّر على من لم يوقع واكتب السبب؛ إن وقّع الجميع تحمل اللائحة «لا أحد».")
        n.setObjectName("etiquette")
        n.setWordWrap(True)
        v.addWidget(n)
        self.t_sign = tableau(["لم يوقع", "الاسم الكامل", "رقم التأجير", "سبب عدم التوقيع"], etirer=3)
        self.t_sign.setMinimumHeight(280)
        self.t_sign.setEditTriggers(self.t_sign.EditTrigger.AllEditTriggers)
        v.addWidget(self.t_sign)
        h = QHBoxLayout()
        b = QPushButton("حفظ وتوليد المحضر ولائحة من لم يوقعوا")
        b.setObjectName("principal")
        b.clicked.connect(lambda: self.generer_collectif())
        h.addWidget(b)
        h.addStretch()
        v.addLayout(h)
        racine.addWidget(c)
        self.fiche_collectif = en_fenetre(self, c, "محضر الدخول / محضر الخروج", "", 980, ("generer_collectif",))
        c2, v2 = carte("محضر الدخول / محضر الخروج")
        h = QHBoxLayout()
        bn = bouton_couleur("محضر دخول أو خروج جديد", "#1565C0", "ajouter")
        bn.clicked.connect(lambda: self.fiche_collectif.ouvrir())
        h.addWidget(bn)
        h.addStretch()
        v2.addLayout(h)
        self.l_collectifs = QLabel()
        self.l_collectifs.setObjectName("etiquette")
        self.l_collectifs.setWordWrap(True)
        v2.addWidget(self.l_collectifs)
        racine.addWidget(c2)
        racine.addStretch()
        self.rafraichir()

    # ---------- التحميل ----------
    def rafraichir(self) -> None:
        actuel = self.personnel.currentData()
        self.personnel.clear()
        self.personnel.addItem("— اختر —", None)
        for r in self.f.conn.execute("SELECT id, prenom_ar || ' ' || nom_ar AS nom FROM personnel WHERE "
                                     "statut='actif' AND categorie<>'directeur' ORDER BY nom_ar, prenom_ar"):
            self.personnel.addItem(r["nom"], r["id"])
        self.personnel.setCurrentIndex(max(0, self.personnel.findData(actuel)))
        if not _rempli(self.date_prise):
            self.date_prise.definir(date.today().isoformat())
        if not _rempli(self.date_pv):
            self.date_pv.definir(date.today().isoformat())
        unites = etab_srv.unites(self.f.conn)
        u = self.unite.currentData()
        self.unite.blockSignals(True)
        self.unite.clear()
        self.unite.addItem("المؤسسة كاملة", None)
        for x in unites:
            self.unite.addItem(x, x)
        self.unite.setCurrentIndex(max(0, self.unite.findData(u)))
        self.unite.blockSignals(False)
        self.unite.setVisible(bool(unites))
        self.l_unite.setVisible(bool(unites))
        self._prises()
        self.remplir_signataires()
        cs = pv.lister_collectifs(self.f.conn)[:5]
        self.l_collectifs.setText("آخر المحاضر: " + "، ".join(
            f"{pv.SENS[r['sens']]} {pv.CONCERNE[r['concerne']]} ({r['date_pv']})" for r in cs) if cs else "")

    def _charger_fiche(self) -> None:
        """يملأ بيانات ملف الموظف المختار في النافذة."""
        pid = self.personnel.currentData()
        p = rh.lire(self.f.conn, pid) if pid is not None else None
        self.ppr.setText(p.ppr if p else "")
        self.cin.setText(p.cin if p else "")
        self.cadre.setCurrentIndex(max(0, self.cadre.findData(p.cadre if p else "")))
        self.date_naissance.definir(p.date_naissance if p and p.date_naissance else None)
        self.adresse.setText(p.adresse if p else "")
        if p is not None and not self.mission.text():
            self.mission.setPlaceholderText(p.fonction or ("التدريس" if p.categorie in ("enseignant", "educatrice")
                                                           else "المهمة"))

    def _prises(self) -> None:
        self.prises = pv.lister_prises(self.f.conn)
        self.t_prises.setRowCount(len(self.prises))
        for i, r in enumerate(self.prises):
            self.t_prises.setItem(i, 0, cellule(r["nom"], r["id"]))
            self.t_prises.setItem(i, 1, cellule(pv.CAS[r["cas"] - 1]))
            self.t_prises.setItem(i, 2, cellule(r["date_prise"]))

    def remplir_signataires(self) -> None:
        self.signataires = pv.personnels(self.f.conn, self.concerne.currentData() or "enseignants",
                                         self.unite.currentData())
        t = self.t_sign
        t.setRowCount(len(self.signataires))
        for i, p in enumerate(self.signataires):
            it = QTableWidgetItem()
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Unchecked)
            it.setData(Qt.UserRole, p["id"])
            t.setItem(i, 0, it)
            t.setItem(i, 1, cellule(f"{p['prenom_ar']} {p['nom_ar']}"))
            t.setItem(i, 2, cellule(p["ppr"] or ""))
            t.setItem(i, 3, QTableWidgetItem(""))

    # ---------- الأفعال ----------
    def _ouvrir(self, chemin) -> None:
        try:
            bureautique.ouvrir(chemin)
        except Exception:  # noqa: BLE001
            pass

    def enregistrer_prise(self):
        if self.personnel.currentData() is None:
            message(self.message, "اختر الموظف(ة).", True)
            return None
        try:
            d, dr, dn = self.date_prise.iso(), self.date_redaction.iso(), self.date_naissance.iso()
        except ValueError:
            message(self.message, "أحد التواريخ غير صحيح.", True)
            return None
        try:
            pv.completer_fiche(self.f.conn, self.personnel.currentData(), ppr=self.ppr.text(), cin=self.cin.text(),
                               cadre=self.cadre.currentData() or "", date_naissance=dn, adresse=self.adresse.text())
            vid = pv.enregistrer_prise(self.f.conn, pv.PriseService(
                self.personnel.currentData(), d or "", self.cas.currentData(), self.reference.text(),
                self.ancien_lieu.text(), self.lieu_naissance.text(), self.mission.text(), dr or ""))
            doc = pv.generer_prise(self.f.conn, self.f.dossier, vid)
        except (pv.ErreurPV, dc.ErreurDocument) as e:
            message(self.message, str(e), True)
            self._prises()
            return None
        self._prises()
        message(self.message, f"وُلّد محضر الالتحاق: {doc.chemin.name}")
        self._ouvrir(doc.chemin)
        return doc

    def _pv_selectionne(self) -> int | None:
        rows = self.t_prises.selectionModel().selectedRows()
        return self.t_prises.item(rows[0].row(), 0).data(Qt.UserRole) if rows else None

    def regenerer_prise(self):
        vid = self._pv_selectionne()
        if vid is None:
            message(self.message, "حدد المحضر في الجدول.", True)
            return None
        try:
            doc = pv.generer_prise(self.f.conn, self.f.dossier, vid)
        except (pv.ErreurPV, dc.ErreurDocument) as e:
            message(self.message, str(e), True)
            return None
        self._ouvrir(doc.chemin)
        return doc

    def supprimer_prise(self) -> None:
        vid = self._pv_selectionne()
        if vid is None:
            message(self.message, "حدد المحضر في الجدول.", True)
            return
        pv.supprimer_prise(self.f.conn, vid)
        self._prises()

    def cocher(self, ligne: int, motif: str) -> None:
        self.t_sign.item(ligne, 0).setCheckState(Qt.Checked)
        self.t_sign.item(ligne, 3).setText(motif)

    def generer_collectif(self):
        try:
            d = self.date_pv.iso()
        except ValueError:
            message(self.message, "تاريخ المحضر غير صحيح.", True)
            return None
        non = [(self.t_sign.item(i, 0).data(Qt.UserRole), self.t_sign.item(i, 3).text())
               for i in range(self.t_sign.rowCount()) if self.t_sign.item(i, 0).checkState() == Qt.Checked]
        try:
            vid = pv.enregistrer_collectif(self.f.conn, self.sens.currentData(), self.concerne.currentData(),
                                           d or "", non, self.unite.currentData())
            doc, doc2 = pv.generer_collectif(self.f.conn, self.f.dossier, vid)
        except (pv.ErreurPV, dc.ErreurDocument) as e:
            message(self.message, str(e), True)
            return None
        message(self.message, f"وُلّد {self.sens.currentText()} ولائحة من لم يوقعوا.")
        self._ouvrir(doc.chemin)
        self._ouvrir(doc2.chemin)
        self.rafraichir()
        return doc, doc2



def _titre_groupe(texte: str) -> QLabel:
    l = QLabel(texte)
    l.setObjectName("titreCarte")
    l.setStyleSheet("margin-top: 8px;")
    return l


def _rempli(c: ChampDate) -> bool:
    return bool(c.text().replace("_", "").replace("/", "").strip())
