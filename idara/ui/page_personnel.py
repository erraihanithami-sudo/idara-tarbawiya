"""صفحة الموظفين: لائحة، بحث، ملف كامل يُدخل مرة واحدة لوثائق الرخص ومحضر التسليم."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
                               QFormLayout,
                               QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMessageBox, QPlainTextEdit, QPushButton, QRadioButton, QVBoxLayout, QWidget)

from idara.services import etablissement as et
from idara.services import import_rh as irh
from idara.services import personnel as rh
from idara.ui.composants import bouton, carte, entete
from idara.ui.formulaires import champ, etiquette
from idara.ui.graphiques import Anneau, BarresGroupees
from idara.ui.saisie import ChampDate, cellule, message, selectionner, tableau
from idara.ui.vitrine import CarteFiltre, FenetreFiche, grille_cartes, icone_triangle, info_bulle

# بطاقات الأرقام: (المفتاح، العنوان، اللون، الأيقونة، سطر تعريفي)؛ المفتاح فئة أو مجموعة فئات
GROUPES = [
    ("tous", "كل العاملين", "#455A64", "personnes", "الموظفون العاملون حالياً"),
    ("enseignant", "الأساتذة", "#1565C0", "document", "أساتذة التعليم الابتدائي"),
    ("educatrice", "التعليم الأولي", "#AD1457", "personnes", "المربيات والمربون"),
    ("directeur", "الإدارة", "#2E7D32", "valider", "المدير والأطر الإدارية"),
    ("agents", "الأعوان والمساعدون", "#EF6C00", "personnes", "الحراس، النظافة، المساعدون"),
    ("incomplet", "ملفات ناقصة", "#C62828", "rappel", "ينقصها ما تحتاجه وثائق الرخص"),
]
AGENTS = ("gardien", "proprete", "assistant", "autre")
COULEURS_CAT = {"enseignant": "#1565C0", "educatrice": "#AD1457", "directeur": "#2E7D32", "assistant": "#6A1B9A",
                "gardien": "#EF6C00", "proprete": "#00838F", "autre": "#757575"}


def _combo_libre(valeurs: list[str]) -> QComboBox:
    c = QComboBox()
    c.setEditable(True)
    c.addItems(valeurs)
    c.setCurrentIndex(-1)
    c.setInsertPolicy(QComboBox.NoInsert)
    return c


class DialogueDepart(QDialog):
    def __init__(self, nom: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("مغادرة الموظف")
        self.setLayoutDirection(Qt.RightToLeft)
        v = QVBoxLayout(self)
        v.addWidget(QLabel(f"{nom}: الملف يبقى محفوظاً، ويُرفع من لائحة العاملين."))
        f = QFormLayout()
        self.statut = QComboBox()
        for k in ("mute", "retraite", "autre"):
            self.statut.addItem(rh.STATUTS[k], k)
        self.le = ChampDate()
        self.le.definir(date.today().isoformat())
        self.remarque = champ("مثال: انتقال إلى مدرسة ...")
        f.addRow("الوضعية", self.statut)
        f.addRow("تاريخ المغادرة", self.le)
        f.addRow("ملاحظة (اختيارية)", self.remarque)
        v.addLayout(f)
        b = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        b.button(QDialogButtonBox.Ok).setText("تسجيل المغادرة")
        b.button(QDialogButtonBox.Cancel).setText("إلغاء")
        b.accepted.connect(self.accept)
        b.rejected.connect(self.reject)
        v.addWidget(b)


class PagePersonnel(QWidget):
    def __init__(self, fenetre):
        super().__init__()
        self.f = fenetre
        self.pid: int | None = None
        self.categorie_dir = False
        racine = QVBoxLayout(self)
        racine.setContentsMargins(40, 32, 40, 32)
        racine.setSpacing(16)
        racine.addWidget(entete("الموارد البشرية",
                                "معلومات الأطر وإحصائياتها. ملف كل موظف يُدخل مرة واحدة (في نافذة منبثقة)، ومنه "
                                "تُملأ وثائق الرخص ومحضر الاستئناف ومحضر التسليم."))
        # ---- بطاقات الأرقام (طلب المدير 2026-11-18: الصفحة للمعلومات والإحصائيات) ----
        self.groupe: str | None = None
        self.cartes: dict[str, CarteFiltre] = {}
        for k, lib, coul, picto, note in GROUPES:
            c_ = CarteFiltre(k, lib, coul, picto, note)
            c_.clique.connect(self.filtrer)
            self.cartes[k] = c_
        racine.addLayout(grille_cartes(list(self.cartes.values()), 3))
        h_ajout = QHBoxLayout()
        b = QPushButton("إضافة موظف جديد")
        b.setObjectName("principal")
        b.clicked.connect(lambda: self.ouvrir_nouveau())
        h_ajout.addWidget(b)
        # خيار ثانٍ: الاستيراد من ملف XML للموارد البشرية (طلب المدير 2026-11-03) أو من ملف Excel لمنصة تبليغ
        # (طلب المدير 2026-11-29)
        b_xml = QPushButton("استيراد من ملف XML أو Excel تبليغ")
        b_xml.setToolTip("ملف تصدير الموارد البشرية (DsAgentExport.xml) أو ملف الموظفين المستخرج من منصة تبليغ "
                         "(AGENT_xxxx.xlsx). تُراجَع النتيجة قبل الاعتماد.")
        b_xml.clicked.connect(self.choisir_xml)
        h_ajout.addWidget(b_xml)
        self.b_ouvrir = QPushButton("فتح ملف الموظف المحدد")
        self.b_ouvrir.setEnabled(False)
        self.b_ouvrir.clicked.connect(lambda: self.ouvrir_vue())
        h_ajout.addWidget(self.b_ouvrir)
        h_ajout.addStretch()
        racine.addLayout(h_ajout)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.hide()
        racine.addWidget(self.message)

        # ---- اللائحة ----
        c, cv = carte()
        self.titre_liste = QLabel()
        self.titre_liste.setObjectName("titreCarte")
        cv.addWidget(self.titre_liste)
        self.effectifs = QLabel()
        self.effectifs.setObjectName("etiquette")
        self.effectifs.setWordWrap(True)
        cv.addWidget(self.effectifs)
        filtres = QHBoxLayout()
        self.recherche = QLineEdit()
        self.recherche.setPlaceholderText("بحث: الاسم، رقم التأجير أو البطاقة الوطنية")
        self.recherche.setClearButtonEnabled(True)
        self.recherche.textChanged.connect(self.chercher)
        filtres.addWidget(self.recherche, 2)
        self.filtre_cat = QComboBox()
        self.filtre_cat.addItem("كل الفئات", None)
        for k, (_, _, pl) in rh.CATEGORIES.items():
            self.filtre_cat.addItem(pl, k)
        self.filtre_cat.currentIndexChanged.connect(lambda _: self.chercher())
        # زر «إظهار المغادرين» حُذف من الواجهة (طلب المدير 2026-11-13)؛ الخانة تبقى داخلياً (غير ظاهرة)
        self.voir_partis = QCheckBox("إظهار المغادرين")
        self.voir_partis.hide()
        self.voir_partis.toggled.connect(lambda _: self.chercher())
        filtres.addWidget(self.filtre_cat, 1)
        cv.addLayout(filtres)
        # قرار المدير 2026-11-03: المهمة بدل الفئة، مع الوحدة المدرسية؛ 2026-11-18: الجدول بعرض الصفحة
        self.liste = tableau(["الاسم", "الوحدة المدرسية", "المهمة", "الفئة", "رقم التأجير", "الإطار", "الدرجة",
                              "التدريس", "الهاتف"], etirer=0)   # 2026-11-19: «اكتمال الملف» صار مثلثاً قرب الاسم
        h = self.liste.horizontalHeader()
        h.setSectionResizeMode(h.ResizeMode.ResizeToContents)
        h.setStretchLastSection(True)
        self.liste.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.liste.setMinimumHeight(360)
        self.liste.itemSelectionChanged.connect(self._selection)
        self.liste.itemDoubleClicked.connect(lambda _: self.ouvrir_vue())
        cv.addWidget(self.liste, 1)
        racine.addWidget(c)
        self.c_graph, self.v_graph = carte("المبيانات")
        self._graphes: list[QWidget] = []
        racine.addWidget(self.c_graph)
        racine.addStretch()

        # ---- الملف: في نافذة منبثقة (طلب المدير 2026-11-18) ----
        c2, fv = carte()
        self.titre = QLabel("موظف جديد")
        self.titre.setObjectName("titreCarte")
        fv.addWidget(self.titre)
        note = QLabel("الحقول المعلَّمة بـ * إجبارية للحفظ. الباقي يُطلب عند توليد وثيقة تحتاجه.")
        note.setObjectName("etiquette")
        note.setWordWrap(True)
        fv.addWidget(note)

        self.c = {}
        for k, aide, ltr in (("nom_ar", "", False), ("prenom_ar", "", False), ("nom_fr", "", True),
                             ("prenom_fr", "", True), ("ppr", "", True), ("cin", "AB123456", True),
                             ("adresse", "", False), ("telephone", "06XXXXXXXX", True),
                             ("niveau_enseigne", "إن لم يُسند قسم", False),
                             ("nb_eleves", "إن لم يُسند قسم", True), ("heures_hebdo", "", True)):
            self.c[k] = champ(aide, ltr)
        for k in rh.CHAMPS_SUGGERES:
            self.c[k] = _combo_libre([])
        self.matiere = QComboBox()
        self.matiere.addItem("— اختر —", "")
        for m in rh.MATIERES:
            self.matiere.addItem(m, m)
        self.r_m, self.r_f = QRadioButton("ذكر"), QRadioButton("أنثى")
        grp = QButtonGroup(self)
        grp.addButton(self.r_m)
        grp.addButton(self.r_f)
        sexe = QWidget()
        sl = QHBoxLayout(sexe)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.addWidget(self.r_m)
        sl.addWidget(self.r_f)
        sl.addStretch()
        self.categorie = QComboBox()
        self.unite = QComboBox()
        self.unite.currentIndexChanged.connect(lambda _: self._changer_unite())
        self.date_aff = ChampDate()

        self.etiquettes = {}

        def section(titre: str, champs: list[tuple[str, QWidget]], cible=None) -> None:
            cible = cible or fv
            t = QLabel(titre)
            t.setObjectName("titreCarte")
            cible.addWidget(t)
            g = QGridLayout()
            g.setHorizontalSpacing(16)
            g.setVerticalSpacing(4)
            for i, (lib, w) in enumerate(champs):
                e = etiquette(lib, w)
                self.etiquettes[lib] = e
                g.addWidget(e, (i // 2) * 2, i % 2)
                g.addWidget(w, (i // 2) * 2 + 1, i % 2)
            cible.addLayout(g)

        def liste_fixe(valeurs) -> QComboBox:
            c = QComboBox()
            c.addItem("— اختر —", "")
            for v in valeurs:
                c.addItem(v, v)
            return c
        self.cadre, self.grade = liste_fixe(rh.CADRES), liste_fixe(rh.GRADES)
        self.fonction = liste_fixe(rh.FONCTIONS)   # قرار المدير 2026-11-03: التدريس أو الإدارة

        section("الهوية", [("النسب *", self.c["nom_ar"]), ("الاسم *", self.c["prenom_ar"]),
                           ("Nom", self.c["nom_fr"]), ("Prénom", self.c["prenom_fr"]),
                           ("النوع *", sexe), ("الفئة *", self.categorie)])
        section("الوضعية الإدارية", [("رقم التأجير", self.c["ppr"]), ("رقم البطاقة الوطنية", self.c["cin"]),
                                     ("الإطار", self.cadre), ("الدرجة", self.grade),
                                     ("المهمة", self.fonction), ("السلك", self.c["cycle"]),
                                     ("الوحدة المدرسية", self.unite)])
        # ---- التنظيم التربوي (نموذج المدير 2026-11-03) ----
        self.d_tanzim = {k: ChampDate() for k, _ in rh.DATES_TANZIM}
        self.echelon = liste_fixe(rh.ECHELONS)
        self.note_insp = champ("مثال: 16.5", ltr=True)
        self.inspecteur = champ("اسم المفتش(ة)")
        self.sans_insp = QCheckBox("لم يخضع(تخضع) للتفتيش بعد")
        self.sans_insp.toggled.connect(lambda c: [w.setEnabled(not c) for w in
                                                  (self.note_insp, self.d_tanzim["date_inspection"], self.inspecteur)])
        self.repos_matin, self.repos_soir = liste_fixe(rh.JOURS), liste_fixe(rh.JOURS)
        self.situation = QComboBox()
        for k, lib in rh.SITUATIONS.items():
            self.situation.addItem(lib, k)
        self.etab_charge = champ()
        self.situation.currentIndexChanged.connect(lambda _: self._maj_situation())
        self.bloc_tanzim = QWidget()
        bt = QVBoxLayout(self.bloc_tanzim)
        bt.setContentsMargins(0, 0, 0, 0)
        fv.addWidget(self.bloc_tanzim)
        section("التنظيم التربوي", [
            ("تاريخ الدرجة", self.d_tanzim["date_grade"]), ("الرتبة", self.echelon),
            ("تاريخ الرتبة", self.d_tanzim["date_echelon"]), ("تاريخ المهمة الحالية", self.d_tanzim["date_fonction"])],
            bt)
        # التفتيش للأساتذة فقط (قرار المدير 2026-11-07: لا تفتيش ولا أنصاف أيام عطلة لمدير المؤسسة)
        self.bloc_insp = QWidget()
        bi = QVBoxLayout(self.bloc_insp)
        bi.setContentsMargins(0, 0, 0, 0)
        section("آخر تفتيش", [
            ("آخر نقطة تفتيش", self.note_insp), ("تاريخ آخر تفتيش", self.d_tanzim["date_inspection"]),
            ("المفتش(ة) الذي منحها", self.inspecteur), ("", self.sans_insp)], bi)
        bt.addWidget(self.bloc_insp)
        self.bloc_charge = QWidget()
        bch = QVBoxLayout(self.bloc_charge)
        bch.setContentsMargins(0, 0, 0, 0)
        g_ch = QGridLayout()
        g_ch.setHorizontalSpacing(16)
        self.l_etab_charge = etiquette("المؤسسة", self.etab_charge)
        for i, (lab, w) in enumerate(((etiquette("التكليف", self.situation), self.situation),
                                      (self.l_etab_charge, self.etab_charge),
                                      (etiquette("تاريخ التكليف", self.d_tanzim["date_charge"]),
                                       self.d_tanzim["date_charge"]))):
            g_ch.addWidget(lab, (i // 2) * 2, i % 2)
            g_ch.addWidget(w, (i // 2) * 2 + 1, i % 2)
        bch.addLayout(g_ch)
        bt.addWidget(self.bloc_charge)
        self.dates = {k: (self.date_aff if k == "date_affectation" else ChampDate()) for k, _ in rh.DATES_CARRIERE}
        # قرار المدير: المسار المهني (الفائض) لا يظهر لفئة المدير
        self.bloc_carriere = QWidget()
        bc = QVBoxLayout(self.bloc_carriere)
        bc.setContentsMargins(0, 0, 0, 0)
        fv.addWidget(self.bloc_carriere)
        section("المسار المهني (لتحديد الفائض)", [(lib, self.dates[k]) for k, lib in rh.DATES_CARRIERE], bc)
        self.exemption = QComboBox()
        for lib, k in (("لا استثناء", ""), ("أستاذ(ة) مبرز(ة)", "agrege"), ("حامل(ة) الدكتوراه", "doctorat")):
            self.exemption.addItem(lib, k)
        self.date_doctorat = ChampDate()
        self.exemption.currentIndexChanged.connect(
            lambda _: self.date_doctorat.setEnabled(self.exemption.currentData() == "doctorat"))
        g_ex = QGridLayout()
        g_ex.setHorizontalSpacing(16)
        g_ex.addWidget(etiquette("الاستثناء من الفائض", self.exemption), 0, 0)
        g_ex.addWidget(self.exemption, 1, 0)
        g_ex.addWidget(etiquette("تاريخ الحصول على الدكتوراه", self.date_doctorat), 0, 1)
        g_ex.addWidget(self.date_doctorat, 1, 1)
        bc.addLayout(g_ex)
        regle = QLabel("من عُيّن بالمديرية قبل إحداث الأكاديميات: يُعتمد 01/09/2002 تاريخاً للتعيين بالأكاديمية "
                       "(يُملأ آلياً عند الحفظ).")
        regle.setObjectName("etiquette")
        regle.setWordWrap(True)
        bc.addWidget(regle)
        self.anciennete = QLabel()
        self.anciennete.setObjectName("etiquette")
        self.anciennete.setWordWrap(True)
        bc.addWidget(self.anciennete)
        self.bloc_ens = QWidget()
        be = QVBoxLayout(self.bloc_ens)
        be.setContentsMargins(0, 0, 0, 0)
        t = QLabel("التدريس")
        t.setObjectName("titreCarte")
        be.addWidget(t)
        aide = QLabel("أسند أقسام السنة الجارية: يُحسب مستوى التدريس وعدد التلاميذ آلياً من لوائح مسار.")
        aide.setObjectName("etiquette")
        aide.setWordWrap(True)
        be.addWidget(aide)
        self.classes = QListWidget()
        self.classes.setMaximumHeight(120)
        self.classes.itemChanged.connect(lambda _: self._maj_enseignement())
        be.addWidget(self.classes)
        self.calcul = QLabel()
        self.calcul.setWordWrap(True)
        be.addWidget(self.calcul)
        g = QGridLayout()
        g.setHorizontalSpacing(16)
        self.matiere_tarl = QComboBox()
        self.matiere_tarl.addItem("نفس مادة التدريس", "")
        for m in rh.MATIERES:
            self.matiere_tarl.addItem(m, m)
        self.classes_tarl = champ("إن اختلفت عن الأقسام المسندة")
        for i, (lib, w) in enumerate((("مادة التدريس (فترة إرساء الموارد)", self.matiere),
                                      ("المادة خلال فترة الدعم TaRL", self.matiere_tarl),
                                      ("الأقسام أو المجموعات خلال فترة الدعم TaRL", self.classes_tarl),
                                      ("ساعات العمل الأسبوعية", self.c["heures_hebdo"]),
                                      ("مستوى التدريس (يدوي)", self.c["niveau_enseigne"]),
                                      ("عدد التلاميذ (يدوي)", self.c["nb_eleves"]))):
            g.addWidget(etiquette(lib, w), (i // 2) * 2, i % 2)
            g.addWidget(w, (i // 2) * 2 + 1, i % 2)
        be.addLayout(g)
        fv.addWidget(self.bloc_ens)
        self.categorie.currentIndexChanged.connect(lambda _: self._maj_categorie())

        section("التواصل", [("العنوان الشخصي", self.c["adresse"]), ("الهاتف", self.c["telephone"])])
        self.dossier = QCheckBox("الملف الإداري للموظف متوفر بالمؤسسة")
        fv.addWidget(self.dossier)
        self.remarques = QPlainTextEdit()
        self.remarques.setPlaceholderText("ملاحظات (تظهر في محضر التسليم)")
        self.remarques.setMaximumHeight(70)
        fv.addWidget(self.remarques)
        self.manquants = QLabel()
        self.manquants.setWordWrap(True)
        fv.addWidget(self.manquants)
        boutons = QHBoxLayout()
        b_save = QPushButton("حفظ")
        b_save.setObjectName("principal")
        b_save.clicked.connect(self.enregistrer)
        self.b_depart = QPushButton("مغادرة (انتقال، تقاعد...)")
        self.b_depart.clicked.connect(self.dialogue_depart)
        self.b_retour = QPushButton("إرجاع إلى العمل")
        self.b_retour.clicked.connect(self.reintegrer)
        self.b_suppr = bouton("حذف الموظف")
        self.b_suppr.setToolTip("لموظف أُدخل خطأً. من غادر المؤسسة يُسجَّل بـ«مغادرة» ليبقى تاريخه.")
        self.b_suppr.clicked.connect(lambda: self.supprimer())
        for b in (b_save, self.b_depart, self.b_retour, self.b_suppr):
            boutons.addWidget(b)
        boutons.addStretch()
        fv.addLayout(boutons)
        # نتيجة الحفظ بجانب الزر أيضاً: رسالة أعلى الصفحة لا تُرى بعد التمرير إلى أسفل الملف
        self.message_bas = QLabel()
        self.message_bas.setWordWrap(True)
        self.message_bas.hide()
        fv.addWidget(self.message_bas)
        fv.addStretch()
        self.fiche = FenetreFiche(self, "ملف الموظف", "الحقول المعلَّمة بـ * إجبارية. الباقي يُطلب عند توليد وثيقة "
                                                     "تحتاجه.", c2)
        self._construire_vue()
        self.rafraichir()
        self.nouveau()

    # ---------- اللائحة ----------

    def rafraichir(self) -> None:
        eff = rh.effectifs(self.f.conn)
        self.effectifs.setText("العاملون حالياً:  " + "   ·   ".join(
            f"{rh.CATEGORIES[k][2]}: {n}" for k, n in eff.items() if n))
        self.unite.clear()
        self.unite.addItem("—", "")
        unites = et.unites(self.f.conn)
        for u in unites:
            self.unite.addItem(u, u)
        self.liste.setColumnHidden(1, not unites)   # مؤسسة بلا وحدات: لا فائدة من العمود
        # مؤسسة مستقلة: لا خانة للوحدة المدرسية (قرار المدير 2026-11-07)
        self.unite.setVisible(bool(unites))
        self.etiquettes["الوحدة المدرسية"].setVisible(bool(unites))
        for k in rh.CHAMPS_SUGGERES:
            w, t = self.c[k], self.c[k].currentText()
            w.clear()
            w.addItems(rh.suggestions(self.f.conn, k))
            w.setEditText(t)
        actifs = rh.lister(self.f.conn)
        self.incomplets = {p.id: m for p in actifs if (m := rh.manquants_documents(self.f.conn, p))}
        n = {"tous": len(actifs), "enseignant": eff["enseignant"], "educatrice": eff["educatrice"],
             "directeur": eff["directeur"], "agents": sum(eff[k] for k in AGENTS), "incomplet": len(self.incomplets)}
        for k, c_ in self.cartes.items():
            c_.definir(n[k])
        self._graphiques(actifs)
        self.chercher()

    def filtrer(self, groupe: str | None) -> None:
        self.groupe = None if groupe in (self.groupe, "tous") else groupe
        self.chercher()

    def _garder(self, p: rh.Personnel) -> bool:
        g = self.groupe
        return (g is None or (g == "agents" and p.categorie in AGENTS) or (g == "incomplet" and p.id in
                getattr(self, "incomplets", set())) or p.categorie == g)

    def chercher(self, _=None) -> None:
        for k, c_ in self.cartes.items():
            c_.definir_actif(k == (self.groupe or "tous"))
        lignes = [p for p in rh.lister(self.f.conn, self.recherche.text(), self.filtre_cat.currentData(),
                                       not self.voir_partis.isChecked()) if self._garder(p)]
        titre = next((lib for k, lib, *_ in GROUPES if k == (self.groupe or "tous")), "")
        self.titre_liste.setText(f"{titre} ({len(lignes)})")
        self.liste.setRowCount(len(lignes))
        for i, p in enumerate(lignes):
            nom = f"{p.prenom_ar} {p.nom_ar}"
            if p.statut != "actif":
                nom += f" ({rh.STATUTS[p.statut]})"
            it = cellule(nom, p.id)
            it.setForeground(QColor(COULEURS_CAT.get(p.categorie, "#455A64")))
            f_ = it.font()
            f_.setBold(True)
            it.setFont(f_)
            self.liste.setItem(i, 0, it)
            self.liste.setItem(i, 1, cellule(p.unite or "—"))
            self.liste.setItem(i, 2, cellule(p.fonction or "—"))
            self.liste.setItem(i, 3, cellule(rh.libelle_categorie(p.categorie, p.sexe)))
            self.liste.setItem(i, 4, cellule(f"\u2066{p.ppr}\u2069" if p.ppr else "—"))
            self.liste.setItem(i, 5, cellule(p.cadre or "—"))
            self.liste.setItem(i, 6, cellule(p.grade or "—"))
            self.liste.setItem(i, 7, cellule(" · ".join(x for x in (p.matiere, p.niveau_enseigne) if x) or "—"))
            self.liste.setItem(i, 8, cellule(f"\u2066{p.telephone}\u2069" if p.telephone else "—"))
            m = getattr(self, "incomplets", {}).get(p.id)
            if m:   # مثلث برتقالي قرب الاسم؛ النافذة الصغيرة تحدد ما ينقص (طلب المدير 2026-11-19)
                it.setIcon(icone_triangle(18))
                it.setToolTip(info_bulle("\n".join(["ملف ناقص لوثائق الرخص ومحضر الاستئناف:"] + m)))
            else:
                it.setToolTip(f"{rh.libelle_categorie(p.categorie, p.sexe)} · رقم التأجير: {p.ppr or '—'}")

    def _graphiques(self, actifs: list) -> None:
        for w in self._graphes:
            w.hide()
            w.setParent(None)
            w.deleteLater()
        self._graphes = []
        self.c_graph.setVisible(bool(actifs))
        if not actifs:
            return
        cats = [k for k in rh.CATEGORIES if any(p.categorie == k for p in actifs)]
        total = len(actifs)
        cont = QWidget()
        ligne = QHBoxLayout(cont)
        ligne.setContentsMargins(0, 0, 0, 0)
        parts = []
        for k in cats:
            n = sum(1 for p in actifs if p.categorie == k)
            parts.append((rh.CATEGORIES[k][2], n, round(100 * n / total, 1)))
        an = Anneau(parts, [COULEURS_CAT.get(k, "#757575") for k in cats], str(total), "موظفاً")
        an.setMinimumHeight(230)
        ligne.addWidget(an, 2)
        self.g_sexe = BarresGroupees(
            [rh.CATEGORIES[k][2] for k in cats],
            [("ذكور", [float(sum(1 for p in actifs if p.categorie == k and p.sexe == "M")) for k in cats], "#1565C0"),
             ("إناث", [float(sum(1 for p in actifs if p.categorie == k and p.sexe == "F")) for k in cats], "#AD1457")],
            maximum=None, suffixe="")
        ligne.addWidget(self.g_sexe, 3)
        self.v_graph.addWidget(cont)
        self._graphes.append(cont)

    def choisir_xml(self) -> None:
        f, _ = QFileDialog.getOpenFileName(self, "ملف الموظفين: XML الموارد البشرية أو Excel تبليغ", "",
                                           "ملفات الموظفين (*.xml *.xlsx);;XML (*.xml);;Excel تبليغ (*.xlsx)")
        if f:
            self.importer_xml(f)

    def importer_xml(self, source, valider: bool | None = None) -> dict | None:
        """يقرأ الملف ويعرض المراجعة؛ valider (للاختبار) يعتمد دون نافذة."""
        try:
            props = irh.comparer(self.f.conn, irh.lire_fichier(source))
        except irh.ErreurImportRH as e:
            message(self.message, str(e), erreur=True)
            return None
        d = DialogueImportRH(props, self)
        if valider is None:
            if d.exec() != QDialog.Accepted:
                return None
        elif not valider:
            return None
        choisis = d.choisies()
        try:
            n = irh.appliquer(self.f.conn, choisis)
        except rh.ErreurPersonnel as e:
            message(self.message, str(e), erreur=True)
            self.rafraichir()
            return None
        tabligh = str(source).lower().endswith((".xlsx", ".xlsm")) if not isinstance(source, bytes) else False
        message(self.message, f"الاستيراد من {'ملف تبليغ' if tabligh else 'ملف XML'}: أُضيف {n['ajoutes']} وحُدِّث "
                              f"{n['maj']}. أكمل ما لا يتضمنه الملف ("
                              + ("الإطار والدرجة والرتبة، " if tabligh else "")
                              + "التفتيش، الأقسام، أنصاف أيام العطلة...) من ملف كل موظف.")
        self.rafraichir()
        return n

    def _selection(self) -> None:
        lignes = {i.row() for i in self.liste.selectedIndexes()}
        self.b_ouvrir.setEnabled(len(lignes) == 1)
        if len(lignes) == 1:
            self.afficher(self.liste.item(lignes.pop(), 0).data(Qt.UserRole))

    def ouvrir_nouveau(self) -> FenetreFiche:
        self.nouveau()
        self.fiche.definir_titre("إضافة موظف جديد")
        self.fiche.ouvrir()
        return self.fiche

    def ouvrir_fiche(self, pid: int | None = None) -> FenetreFiche | None:
        if pid is not None:
            self.afficher(pid)
        if self.pid is None:
            return None
        self.fiche.definir_titre("ملف الموظف: " + self.titre.text().split(" · ")[0])
        self.fiche.ouvrir()
        return self.fiche

    # ---------- الصفحة الجامعة للموظف (توجيه المدير 2026-11-29: مظهر بطاقة التلميذ) ----------

    def _construire_vue(self) -> None:
        from PySide6.QtWidgets import QFrame, QStackedWidget
        from idara.ui import vue_eleve as vu
        from idara.ui.rihab import FluxLayout
        from idara.ui.vitrine import bouton_couleur
        self.c_vue = QWidget()
        self.c_vue.setObjectName("vueEleve")
        self.c_vue.setAttribute(Qt.WA_StyledBackground, True)
        self.c_vue.setStyleSheet(vu.STYLE)
        fv = QVBoxLayout(self.c_vue)
        fv.setContentsMargins(6, 6, 6, 6)
        fv.setSpacing(18)
        tete = QFrame()
        tete.setObjectName("carteVue")
        tv = QVBoxLayout(tete)
        tv.setContentsMargins(24, 20, 24, 20)
        tv.setSpacing(16)
        h = QHBoxLayout()
        h.setSpacing(16)
        self.v_avatar = vu.Avatar(84)
        h.addWidget(self.v_avatar, 0, Qt.AlignTop)
        iv = QVBoxLayout()
        iv.setSpacing(4)
        self.v_nom = QLabel()
        self.v_nom.setObjectName("nomVue")
        self.v_sous = QLabel()
        self.v_sous.setObjectName("niveauVue")
        self.v_sous.setWordWrap(True)
        self.v_puce = QLabel()
        self.v_puce.setObjectName("puceVue")
        self.v_puce.setTextInteractionFlags(Qt.TextSelectableByMouse)
        iv.addWidget(self.v_nom)
        iv.addWidget(self.v_sous)
        lc = QHBoxLayout()
        lc.addWidget(self.v_puce)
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
        for n, (lib, pic) in enumerate((("نظرة عامة", "rappel"), ("الوضعية الإدارية والمسار", "document"),
                                         ("التواصل والملاحظات", "personnes"))):
            b = vu.onglet(lib, pic)
            b.clicked.connect(lambda _=False, k=n: self.choisir_onglet_vue(k))
            self.onglets_vue.append(b)
            bo.addWidget(b)
        h.addWidget(barre, 0, Qt.AlignVCenter)
        tv.addLayout(h)
        lp = QFrame()
        lp.setObjectName("ligneProfs")
        hp = QHBoxLayout(lp)
        hp.setContentsMargins(16, 10, 16, 10)
        hp.setSpacing(12)
        hp.addWidget(vu.pastille_carree("calendrier", "#059669", 38))
        t = QLabel("الأقسام المسندة")
        t.setObjectName("titreSection")
        hp.addWidget(t)
        self.v_classes = QLabel()
        self.v_classes.setObjectName("ligneInfo")
        self.v_classes.setWordWrap(True)
        hp.addWidget(self.v_classes, 1)
        tv.addWidget(lp)
        fv.addWidget(tete)

        self.pile_vue = QStackedWidget()
        w0 = QWidget()
        g0 = QGridLayout(w0)
        g0.setContentsMargins(0, 0, 0, 0)
        g0.setSpacing(18)
        self.v_alertes = vu.CarteSection("التنبيهات", "ما ينقص الملف لتوليد الوثائق وتدبير الوضعية", "rappel",
                                         "#D97706")
        self.v_badge_alertes = vu.badge("مهم", "#D97706")
        self.v_alertes.ajouter_droite(self.v_badge_alertes)
        self.v_ens = vu.CarteSection("التدريس", "المستوى وعدد التلاميذ والمادة والساعات", "statistiques", "#1565C0")
        self.v_conges = vu.CarteSection("الرخص", "الرخص المسجلة في البرنامج لهذا الموظف", "calendrier", "#059669")
        self.v_badge_conges = vu.badge("0 رخصة", "#059669")
        self.v_conges.ajouter_droite(self.v_badge_conges)
        self.v_t_conges = tableau(["نوع الرخصة", "من", "إلى", "المدة"], etirer=0)
        self.v_t_conges.setMinimumHeight(150)
        self.v_conges.corps.addWidget(self.v_t_conges)
        self.v_vide_conges = vu.etat_vide("calendrier", "لا توجد رخص مسجلة", "تُسجَّل الرخص من صفحة «الرخص»")
        self.v_conges.corps.addWidget(self.v_vide_conges)
        self.v_docs = vu.CarteSection("الوثائق المولدة", "طلبات الرخص والمحاضر والشهادات الخاصة بالموظف", "document",
                                      vu.INDIGO)
        self.v_badge_docs = vu.badge("0 وثيقة", vu.INDIGO)
        self.v_docs.ajouter_droite(self.v_badge_docs)
        g0.addWidget(self.v_alertes, 0, 0)
        g0.addWidget(self.v_ens, 0, 1)
        g0.addWidget(self.v_conges, 1, 0)
        g0.addWidget(self.v_docs, 1, 1)
        self.pile_vue.addWidget(w0)
        w1 = QWidget()
        h1 = QHBoxLayout(w1)
        h1.setContentsMargins(0, 0, 0, 0)
        h1.setSpacing(18)
        c_adm = vu.CarteSection("الوضعية الإدارية", "الإطار والدرجة والرتبة وآخر تفتيش", "modifier", "#1565C0")
        self.v_g_adm = QGridLayout()
        self.v_g_adm.setHorizontalSpacing(10)
        self.v_g_adm.setVerticalSpacing(8)
        c_adm.corps.addLayout(self.v_g_adm)
        c_adm.corps.addStretch()
        c_car = vu.CarteSection("المسار المهني والأقدمية", "تواريخ التوظيف والتعيين والأقدمية بالسنوات", "calendrier",
                                "#7C3AED")
        self.v_g_car = QGridLayout()
        self.v_g_car.setHorizontalSpacing(10)
        self.v_g_car.setVerticalSpacing(8)
        c_car.corps.addLayout(self.v_g_car)
        c_car.corps.addStretch()
        h1.addWidget(c_adm, 1)
        h1.addWidget(c_car, 1)
        self.pile_vue.addWidget(w1)
        w2 = QWidget()
        h2 = QHBoxLayout(w2)
        h2.setContentsMargins(0, 0, 0, 0)
        h2.setSpacing(18)
        self.v_contact = vu.CarteSection("التواصل", "العنوان الشخصي والهاتف", "personnes", "#0284C7")
        self.v_notes = vu.CarteSection("الملاحظات والملف الإداري", "تظهر الملاحظات في محضر التسليم", "ouvrir",
                                       "#DB2777")
        h2.addWidget(self.v_contact, 1)
        h2.addWidget(self.v_notes, 1)
        self.pile_vue.addWidget(w2)
        fv.addWidget(self.pile_vue)

        ba = QFrame()
        ba.setObjectName("barreActions")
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
        self.v_b_modifier = bouton_couleur("تعديل المعلومات", "#0284C7", "modifier")
        self.v_b_modifier.clicked.connect(self.modifier_depuis_vue)
        self.v_b_conge = bouton_couleur("الرخص", "#059669", "calendrier", "صفحة الرخص: طلب رخصة وتتبعها")
        self.v_b_conge.clicked.connect(lambda: self._aller_depuis_vue("الرخص"))
        self.v_b_dossier = bouton_couleur("ملفات الأساتذة", vu.INDIGO, "envoyer", "طلب ملف أستاذ وإرساله")
        self.v_b_dossier.clicked.connect(lambda: self._aller_depuis_vue("ملفات الأساتذة"))
        self.v_b_tarqiya = bouton_couleur("الترقية", "#F59E0B", "statistiques", "الترقية في الرتبة")
        self.v_b_tarqiya.clicked.connect(lambda: self._aller_depuis_vue("الترقية في الرتبة"))
        self.v_b_depart = bouton_couleur("المغادرة", "#E11D48", "sortie", "انتقال، تقاعد...")
        self.v_b_depart.clicked.connect(self.dialogue_depart)
        self.v_b_copier = bouton_couleur("نسخ رقم التأجير", "#0891B2", "exporter")
        self.v_b_copier.clicked.connect(self.copier_ppr)
        # تتبع الحمل (طلب المدير 2026-12-01): للموظفات فقط، ولا يُطبع
        self.v_b_grossesse = bouton_couleur("تتبع الحمل", "#DB2777", "calendrier",
                                            "تاريخ الولادة المرتقب لتهيئة الرخصة والتعويض (لا يُطبع)")
        self.v_b_grossesse.clicked.connect(lambda: self.ouvrir_grossesse())
        for b in (self.v_b_modifier, self.v_b_conge, self.v_b_dossier, self.v_b_tarqiya, self.v_b_depart,
                  self.v_b_copier, self.v_b_grossesse):
            ha.addWidget(b)
        fv.addWidget(ba)
        fv.addStretch()
        self.vue = FenetreFiche(self, "بطاقة الموظف", "", self.c_vue, 1280)
        self.vue.entete.sous.hide()
        self.choisir_onglet_vue(0)

    def choisir_onglet_vue(self, k: int) -> None:
        self.pile_vue.setCurrentIndex(k)
        for n, b in enumerate(self.onglets_vue):
            b.setChecked(n == k)

    def ouvrir_vue(self, pid: int | None = None) -> FenetreFiche | None:
        if pid is not None:
            self.afficher(pid)
        if self.pid is None:
            return None
        self.afficher_vue()
        self.choisir_onglet_vue(0)
        self.vue.definir_titre("بطاقة الموظف: " + self.v_nom.text())
        self.vue.ouvrir()
        return self.vue

    def afficher_vue(self) -> None:
        from idara.services import textes as tx
        from idara.services import vue_personnel as vp
        from idara.ui import vue_eleve as vu
        v = vp.vue_ensemble(self.f.conn, self.pid)
        p = v["personnel"]
        self.v_nom.setText(v["nom"])
        self.v_avatar.definir(v["initiales"], p.sexe)
        morceaux = [x for x in (rh.cadre_accorde(p.cadre, p.sexe) if p.cadre else v["categorie"], p.grade,
                                p.fonction, p.unite) if x]
        self.v_sous.setText(" — ".join(morceaux) + f" · {v['statut']}")
        self.v_puce.setText(f"رقم التأجير: \u2066{p.ppr or 'غير مسجل'}\u2069    البطاقة الوطنية: "
                            f"\u2066{p.cin or 'غير مسجلة'}\u2069")
        e = v["enseignement"]
        self.v_classes.setText("   ·   ".join(e["classes"]) if e and e["classes"]
                               else ("لا قسم مسند في السنة الجارية." if e is not None
                                     else "لا تدريس: " + v["categorie"] + "."))
        # التنبيهات
        vu.vider(self.v_alertes.corps)
        al = v["alertes"]
        self.v_badge_alertes.setVisible(any(n == "important" for _, n in al))
        for texte, niv in al:
            lab = QLabel(texte)
            lab.setObjectName("alerteImportante" if niv == "important" else "alerteInfo")
            lab.setWordWrap(True)
            self.v_alertes.corps.addWidget(lab)
        if not al:
            self.v_alertes.corps.addWidget(vu.etat_vide("valider", "لا توجد تنبيهات", "الملف مكتمل في البرنامج"))
        self.v_alertes.corps.addStretch()
        # التدريس
        vu.vider(self.v_ens.corps)
        if e is None:
            self.v_ens.corps.addWidget(vu.etat_vide("personnes", "لا تدريس", "هذه الفئة لا تُسند إليها أقسام"))
        else:
            for lib, val in (("مستوى التدريس", e["niveau"]), ("عدد التلاميذ", e["nb_eleves"]),
                             ("مادة التدريس", p.matiere), ("ساعات العمل الأسبوعية", p.heures_hebdo),
                             ("السلك", p.cycle)):
                lab = QLabel(f"{lib}: {val if val not in (None, '') else 'غير مسجل'}")
                lab.setObjectName("ligneInfo")
                lab.setWordWrap(True)
                self.v_ens.corps.addWidget(lab)
        self.v_ens.corps.addStretch()
        # الرخص
        cg_ = v["conges"]
        self.v_badge_conges.setText(f"{len(cg_)} رخصة")
        self.v_t_conges.setRowCount(len(cg_))
        for n, c in enumerate(cg_):
            for j, x in enumerate((c["type"], tx.date_chiffres(c["date_debut"]), tx.date_chiffres(c["date_fin"]),
                                   f"{c['duree_jours']} يوماً")):
                self.v_t_conges.setItem(n, j, cellule(x))
        self.v_t_conges.setVisible(bool(cg_))
        self.v_vide_conges.setVisible(not cg_)
        # الوثائق
        vu.vider(self.v_docs.corps)
        dl = v["documents"]
        self.v_badge_docs.setText(f"{len(dl)} وثيقة")
        for d in dl[:6]:
            lab = QLabel(f"{d['titre']}   ·   {tx.date_chiffres(d['date_generation'][:10])}")
            lab.setObjectName("ligneInfo")
            self.v_docs.corps.addWidget(lab)
        if len(dl) > 6:
            lab = QLabel(f"و{len(dl) - 6} وثائق أخرى في الأرشيف.")
            lab.setObjectName("sousSection")
            self.v_docs.corps.addWidget(lab)
        if not dl:
            self.v_docs.corps.addWidget(vu.etat_vide("ouvrir", "لا توجد وثائق مولدة",
                                                     "تظهر هنا طلبات الرخص والمحاضر الخاصة بالموظف"))
        self.v_docs.corps.addStretch()

        def grille(g, infos):
            vu.vider(g)
            for n, (lib, val) in enumerate(infos):
                a = QLabel(lib)
                a.setObjectName("sousSection")
                b = QLabel(str(val) if val not in (None, "") else "غير مسجل")
                b.setObjectName("ligneInfo")
                b.setWordWrap(True)
                b.setTextInteractionFlags(Qt.TextSelectableByMouse)
                g.addWidget(a, n, 0)
                g.addWidget(b, n, 1)
            g.setColumnStretch(1, 1)

        def d_(x):
            return tx.date_chiffres(x) if x else ""
        note = "لم يخضع للتفتيش بعد" if p.sans_inspection else p.note_inspection
        grille(self.v_g_adm, [("الفئة", v["categorie"]), ("الإطار", p.cadre), ("الدرجة", p.grade),
                              ("تاريخ الدرجة", d_(p.date_grade)), ("الرتبة", p.echelon),
                              ("تاريخ الرتبة", d_(p.date_echelon)), ("المهمة", p.fonction),
                              ("آخر نقطة تفتيش", note), ("تاريخ آخر تفتيش", d_(p.date_inspection)),
                              ("المفتش(ة)", p.inspecteur)])
        an = v["anciennetes"]

        def ans(k):
            return f"{an[k]} سنة" if an.get(k) is not None else ""
        grille(self.v_g_car, [("تاريخ الازدياد", d_(p.date_naissance)), ("السن", ans("age")),
                              ("تاريخ التوظيف", d_(p.date_recrutement)), ("الأقدمية في الوظيفة", ans("fonction")),
                              ("التعيين بالأكاديمية", d_(p.date_affectation_academie)),
                              ("التعيين بالمديرية", d_(p.date_affectation_direction)),
                              ("الالتحاق بالمؤسسة", d_(p.date_affectation)),
                              ("الأقدمية بالمؤسسة", ans("etablissement"))])
        for carte_, lignes in ((self.v_contact, [("العنوان الشخصي", p.adresse), ("الهاتف", p.telephone)]),
                               (self.v_notes, [("الملف الإداري", "متوفر بالمؤسسة" if p.dossier_disponible
                                                else "غير مؤشَّر عليه كمتوفر"),
                                               ("الملاحظات", p.remarques)])):
            vu.vider(carte_.corps)
            for lib, val in lignes:
                lab = QLabel(f"{lib}: {val or 'غير مسجل'}")
                lab.setObjectName("ligneInfo")
                lab.setWordWrap(True)
                lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
                carte_.corps.addWidget(lab)
            carte_.corps.addStretch()
        self.v_b_depart.setVisible(p.statut == "actif")
        self.v_b_grossesse.setVisible(p.sexe == "F" and p.statut == "actif")
        self.v_b_grossesse.setText("تتبع الحمل" + (" · جارٍ" if v.get("grossesse") else ""))

    # ---------- تتبع الحمل ----------

    def _construire_grossesse(self) -> None:
        from PySide6.QtWidgets import QGridLayout, QPushButton

        from idara.ui.formulaires import etiquette
        from idara.ui.saisie import ChampDate
        w = QWidget()
        g = QGridLayout(w)
        g.setHorizontalSpacing(16)
        self.g_date = ChampDate()
        self.g_remarques = QLineEdit()
        self.g_remarques.setPlaceholderText("مثلاً: تعويض مقترح للقسم")
        g.addWidget(etiquette("تاريخ الولادة المرتقب *", self.g_date), 0, 0)
        g.addWidget(self.g_date, 1, 0)
        g.addWidget(etiquette("ملاحظات", self.g_remarques), 0, 1)
        g.addWidget(self.g_remarques, 1, 1)
        l = QLabel("معطى خاص: يظهر في بطاقة الموظفة وفي «ماذا أفعل اليوم؟» قبل الموعد بثلاثين يوماً، ولا يُطبع "
                   "في أي وثيقة. يُغلق التتبع تلقائياً عند تسجيل رخصة الولادة.")
        l.setObjectName("etiquette")
        l.setWordWrap(True)
        g.addWidget(l, 2, 0, 1, 2)
        self.msg_grossesse = QLabel()
        self.msg_grossesse.setWordWrap(True)
        self.msg_grossesse.hide()
        g.addWidget(self.msg_grossesse, 3, 0, 1, 2)
        h = QHBoxLayout()
        b = QPushButton("حفظ")
        b.setObjectName("principal")
        b.clicked.connect(lambda: self.enregistrer_grossesse())
        self.g_b_cloturer = QPushButton("إغلاق التتبع")
        self.g_b_cloturer.clicked.connect(lambda: self.cloturer_grossesse())
        h.addWidget(b)
        h.addWidget(self.g_b_cloturer)
        h.addStretch()
        g.addLayout(h, 4, 0, 1, 2)
        self.fiche_grossesse = FenetreFiche(self, "تتبع الحمل", "تاريخ الولادة المرتقب فقط.", w, 640)

    def ouvrir_grossesse(self) -> "FenetreFiche | None":
        from idara.services import grossesse as gr
        if self.pid is None:
            return None
        if not hasattr(self, "fiche_grossesse"):
            self._construire_grossesse()
        s = gr.suivi(self.f.conn, self.pid)
        self.g_date.definir(s.date_prevue if s else None)
        self.g_remarques.setText(s.remarques if s else "")
        self.g_b_cloturer.setVisible(s is not None)
        self.msg_grossesse.hide()
        self.fiche_grossesse.definir_titre("تتبع الحمل: " + self.v_nom.text())
        self.fiche_grossesse.ouvrir()
        return self.fiche_grossesse

    def enregistrer_grossesse(self) -> bool:
        from idara.services import grossesse as gr
        try:
            gr.enregistrer(self.f.conn, self.pid, self.g_date.iso() or "", self.g_remarques.text())
        except (gr.ErreurGrossesse, ValueError) as x:
            message(self.msg_grossesse, str(x), True)
            return False
        self.fiche_grossesse.hide()
        self.afficher_vue()
        return True

    def cloturer_grossesse(self) -> None:
        from idara.services import grossesse as gr
        gr.cloturer(self.f.conn, self.pid)
        self.fiche_grossesse.hide()
        self.afficher_vue()

    def modifier_depuis_vue(self):
        self.vue.hide()
        return self.ouvrir_fiche()

    def _aller_depuis_vue(self, page: str) -> None:
        self.vue.hide()
        self.f.aller_a(page)

    def copier_ppr(self) -> str | None:
        from PySide6.QtWidgets import QApplication
        if self.pid is None:
            return None
        ppr = rh.lire(self.f.conn, self.pid).ppr
        if not ppr:
            message(self.message, "رقم التأجير غير مسجل في ملف الموظف.", True)
            return None
        QApplication.clipboard().setText(ppr)
        message(self.message, f"نُسخ رقم التأجير \u2066{ppr}\u2069.")
        return ppr

    # ---------- الملف ----------

    def _categories(self, directeur: bool) -> None:
        self.categorie.blockSignals(True)
        self.categorie.clear()
        for k, (m, f, _) in rh.CATEGORIES.items():
            if (k == "directeur") == directeur:
                self.categorie.addItem(m if k == "directeur" else f"{m} / {f}", k)
        self.categorie.setEnabled(not directeur)
        self.categorie.blockSignals(False)

    def _remplir_classes(self, coches: list[int]) -> None:
        self.classes.blockSignals(True)
        self.classes.clear()
        # قرار المدير 2026-11-28: لا تظهر إلا أقسام الوحدة المدرسية المختارة؛
        # قسم مسند من وحدة أخرى يبقى ظاهراً كي لا يُلغى إسناده دون علم المستعمل.
        unite = self.unite.currentData() or None
        lignes = list(rh.classes_annee(self.f.conn, unite))
        if unite and coches:
            vus = {r["id"] for r in lignes}
            lignes += [r for r in rh.classes_annee(self.f.conn) if r["id"] in coches and r["id"] not in vus]
        for r in lignes:
            texte = f"{r['code']}  ·  {r['effectif']} تلميذاً"
            if r["enseignants"] and r["id"] not in coches:
                texte += f"  ·  مسند إلى: {r['enseignants']}"
            it = QListWidgetItem(texte)
            it.setData(Qt.UserRole, r["id"])
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if r["id"] in coches else Qt.Unchecked)
            self.classes.addItem(it)
        if not self.classes.count():
            self.classes.addItem("لا أقسام لهذه الوحدة في السنة الجارية." if unite
                                 else "لا أقسام في السنة الجارية بعد (استورد لوائح مسار).")
        self.classes.blockSignals(False)

    def _changer_unite(self) -> None:
        if not hasattr(self, "classes"):
            return
        self._remplir_classes(self.classes_cochees())
        self._maj_enseignement()

    def classes_cochees(self) -> list[int]:
        return [self.classes.item(i).data(Qt.UserRole) for i in range(self.classes.count())
                if self.classes.item(i).data(Qt.UserRole) is not None
                and self.classes.item(i).checkState() == Qt.Checked]

    def _maj_situation(self) -> None:
        s = self.situation.currentData()
        for w in (self.etab_charge, self.d_tanzim["date_charge"], self.l_etab_charge,
                  self.etiquettes.get("تاريخ التكليف")):
            if w is not None:
                w.setEnabled(s != "normal")
        self.l_etab_charge.setText("المؤسسة الأصلية" if s == "charge_in" else "مؤسسة التكليف")

    def _maj_categorie(self) -> None:
        cat = self.categorie.currentData()
        self.bloc_tanzim.setVisible(cat in ("enseignant", "directeur", "assistant"))
        self.bloc_charge.setVisible(cat == "enseignant")
        self.bloc_insp.setVisible(cat == "enseignant")
        if not self.fonction.currentData() and rh.fonction_par_defaut(cat or ""):
            self.fonction.setCurrentIndex(self.fonction.findData(rh.fonction_par_defaut(cat)))
        self.bloc_ens.setVisible(cat in ("enseignant", "educatrice"))
        directeur = cat == "directeur"
        self.bloc_carriere.setVisible(not directeur)
        self.c["cycle"].setVisible(not directeur)
        self.etiquettes["السلك"].setVisible(not directeur)

    def _maj_enseignement(self) -> None:
        ids = self.classes_cochees()
        manuel = not ids
        for k in ("niveau_enseigne", "nb_eleves"):
            self.c[k].setEnabled(manuel)
        if ids:
            e = rh.enseignement(self.f.conn, rh.Personnel(classes=ids))
            self.calcul.setText(f"محسوب من الأقسام: {e['niveau']} · {e['nb_eleves']} تلميذاً")
            self.calcul.show()
        else:
            self.calcul.hide()

    def nouveau(self) -> None:
        self.pid = None
        self.liste.clearSelection()
        self.afficher_personnel(rh.Personnel())
        self.titre.setText("موظف جديد")
        self.c["nom_ar"].setFocus()

    def afficher(self, pid: int) -> None:
        self.afficher_personnel(rh.lire(self.f.conn, pid))

    def afficher_personnel(self, p: rh.Personnel) -> None:
        self.pid = p.id
        self._categories(p.categorie == "directeur")
        self.categorie.setCurrentIndex(max(0, self.categorie.findData(p.categorie)))
        for k, w in self.c.items():
            v = getattr(p, k)
            v = "" if v is None else str(v)
            w.setEditText(v) if isinstance(w, QComboBox) else w.setText(v)
        for r in (self.r_m, self.r_f):
            r.setAutoExclusive(False)
            r.setChecked(False)
            r.setAutoExclusive(True)
        if p.sexe:
            (self.r_f if p.sexe == "F" else self.r_m).setChecked(True)
        self.unite.setCurrentIndex(max(0, self.unite.findData(p.unite)))
        self.exemption.setCurrentIndex(max(0, self.exemption.findData(p.exemption_fa or "")))
        self.date_doctorat.definir(p.date_exemption_fa or None)
        self.date_doctorat.setEnabled(p.exemption_fa == "doctorat")
        for k, w in self.d_tanzim.items():
            w.definir(getattr(p, k) or None)
        self.note_insp.setText("" if p.note_inspection in (None, "") else f"{float(p.note_inspection):g}")
        self.inspecteur.setText(p.inspecteur or "")
        self.sans_insp.setChecked(bool(p.sans_inspection))
        self.situation.setCurrentIndex(max(0, self.situation.findData(p.situation or "normal")))
        self.etab_charge.setText(p.etab_charge or "")
        self.matiere_tarl.setCurrentIndex(max(0, self.matiere_tarl.findData(p.matiere_tarl or "")))
        self.classes_tarl.setText(p.classes_tarl or "")
        self._maj_situation()
        for w, val, n in ((self.cadre, p.cadre, len(rh.CADRES)), (self.grade, p.grade, len(rh.GRADES)),
                          (self.fonction, p.fonction, len(rh.FONCTIONS)),
                          (self.echelon, p.echelon, len(rh.ECHELONS)), (self.repos_matin, p.repos_matin, len(rh.JOURS)),
                          (self.repos_soir, p.repos_soir, len(rh.JOURS)),
                          (self.matiere, None, len(rh.MATIERES))):
            while w.count() > n + 1:  # حذف القيم القديمة المضافة لعرض سابق
                w.removeItem(w.count() - 1)
            if val is None:
                continue
            j = w.findData(val or "")
            if j < 0:  # قيمة مكتوبة يدوياً قبل اعتماد القائمة
                w.addItem(f"{val} (اختر من القائمة)", val)
                j = w.count() - 1
            w.setCurrentIndex(j)
        i = self.matiere.findData(p.matiere)
        if i < 0:  # قيمة قديمة مكتوبة يدوياً قبل اعتماد القائمة: تظهر وتُطلب إعادة الاختيار
            self.matiere.addItem(f"{p.matiere} (اختر من القائمة)", p.matiere)
            i = self.matiere.count() - 1
        self.matiere.setCurrentIndex(i)
        for k, w in self.dates.items():
            w.definir(getattr(p, k) or None)
        a = rh.anciennetes(p)
        morceaux = [f"{lib}: {a[k]} سنة" for k, lib in (("age", "السن"), ("fonction", "الأقدمية في الوظيفة"),
                    ("academie", "بالأكاديمية"), ("direction", "بالمديرية"), ("etablissement", "بالمؤسسة"))
                    if a[k] is not None]
        self.anciennete.setText(" · ".join(morceaux))
        self.anciennete.setVisible(bool(morceaux))
        self.dossier.setChecked(p.dossier_disponible)
        self.remarques.setPlainText(p.remarques)
        self._remplir_classes(p.classes)
        self._maj_categorie()
        self._maj_enseignement()
        self.statut, self.date_depart = p.statut, p.date_depart
        if p.id:
            etat = "" if p.statut == "actif" else f" · {rh.STATUTS[p.statut]} منذ {p.date_depart}"
            self.titre.setText(f"{p.prenom_ar} {p.nom_ar} · {rh.libelle_categorie(p.categorie, p.sexe)}{etat}")
            m = rh.manquants_documents(self.f.conn, p)
            mc = rh.manquants_carriere(p)
            lignes = ["ينقص لوثائق الرخص ومحضر الاستئناف: " + "، ".join(m) if m
                      else "الملف مكتمل لوثائق الرخص ومحضر الاستئناف."]
            if mc:
                lignes.append("ينقص لتحديد الفائض: " + "، ".join(mc))
            self.manquants.setObjectName("alerte" if (m or mc) else "ok")
            self.manquants.setText("\n".join(lignes))
            self.manquants.style().unpolish(self.manquants)
            self.manquants.style().polish(self.manquants)
            self.manquants.show()
        else:
            self.manquants.hide()
        self.b_depart.setVisible(bool(p.id) and p.statut == "actif" and p.categorie != "directeur")
        self.b_retour.setVisible(bool(p.id) and p.statut != "actif")
        self.b_suppr.setVisible(bool(p.id) and p.categorie != "directeur")
        self.message.hide()
        self.message_bas.hide()

    def lire_formulaire(self) -> rh.Personnel:
        v = {k: (w.currentText() if isinstance(w, QComboBox) else w.text()) for k, w in self.c.items()}
        v["matiere"] = self.matiere.currentData() or ""
        v["cadre"] = self.cadre.currentData() or ""
        v["fonction"] = self.fonction.currentData() or ""
        v["echelon"] = self.echelon.currentData() or ""
        v["repos_matin"], v["repos_soir"] = self.repos_matin.currentData() or "", self.repos_soir.currentData() or ""
        v["note_inspection"], v["inspecteur"] = self.note_insp.text(), self.inspecteur.text()
        v["sans_inspection"] = self.sans_insp.isChecked()
        v["situation"], v["etab_charge"] = self.situation.currentData(), self.etab_charge.text()
        v["matiere_tarl"], v["classes_tarl"] = self.matiere_tarl.currentData() or "", self.classes_tarl.text()
        v["grade"] = self.grade.currentData() or ""
        v["exemption_fa"] = self.exemption.currentData() or ""
        try:
            v["date_exemption_fa"] = self.date_doctorat.iso() if v["exemption_fa"] == "doctorat" else ""
        except ValueError:
            raise rh.ErreurPersonnel("تاريخ الحصول على الدكتوراه غير صحيح.") from None
        dates = {}
        for k, lib in rh.DATES_CARRIERE + rh.DATES_TANZIM:
            try:
                dates[k] = (self.dates.get(k) or self.d_tanzim[k]).iso()
            except ValueError:
                raise rh.ErreurPersonnel(f"{lib} غير صحيح.") from None
        ids = self.classes_cochees()
        if ids:
            v["niveau_enseigne"], v["nb_eleves"] = "", ""
        sexe = "F" if self.r_f.isChecked() else "M" if self.r_m.isChecked() else ""
        return rh.Personnel(**v, sexe=sexe, categorie=self.categorie.currentData(),
                            unite=self.unite.currentData() or "", **dates,
                            dossier_disponible=self.dossier.isChecked(),
                            remarques=self.remarques.toPlainText().strip(), id=self.pid,
                            classes=ids if self.categorie.currentData() in ("enseignant", "educatrice") else [],
                            statut=getattr(self, "statut", "actif"), date_depart=getattr(self, "date_depart", ""))

    def enregistrer(self) -> int | None:
        try:
            p = self.lire_formulaire()
            p.valider()   # الحقول الأساسية أولاً (النسب، الاسم، النوع...)
            # معطيات التنظيم التربوي (قرار المدير 2026-11-03) تُطلب بتنبيه ولا تمنع الحفظ (تصحيح 2026-11-04):
            # ملف XML لا يتضمن التفتيش، فكان كل تعديل لأستاذ مستورد (الساعات، الوحدة...) يُرفض كله.
            m = rh.obligatoires_manquants(p)
            pid = rh.enregistrer(self.f.conn, p)
        except rh.ErreurPersonnel as e:
            message(self.message, str(e), True)
            message(self.message_bas, "لم يُحفظ الملف: " + str(e), True)
            return None
        self.rafraichir()
        self.afficher(pid)
        ligne = next((i for i in range(self.liste.rowCount())
                      if self.liste.item(i, 0).data(Qt.UserRole) == pid), None)
        if ligne is not None:
            self.liste.blockSignals(True)
            selectionner(self.liste, ligne)
            self.liste.blockSignals(False)
        if m:
            txt = ("حُفظ ملف الموظف. ينقصه لوثيقة التنظيم التربوي: " + "، ".join(m) +
                   ". إن لم يخضع(تخضع) للتفتيش بعد، أشّر على الخانة الخاصة بذلك.")
            message(self.message, txt, True)
            message(self.message_bas, txt, True)
        else:
            message(self.message, "حُفظ ملف الموظف.")
            message(self.message_bas, "حُفظ ملف الموظف.")
        self.fiche.definir_titre("ملف الموظف: " + self.titre.text().split(" · ")[0])
        return pid

    def supprimer(self, confirmer: bool = True) -> bool:
        if self.pid is None:
            return False
        nom = self.titre.text().split(" · ")[0]
        if confirmer and QMessageBox.question(
                self, "حذف الموظف", f"سيُحذف ملف «{nom}» نهائياً. متابعة؟") != QMessageBox.Yes:
            return False
        try:
            rh.supprimer(self.f.conn, self.pid)
        except rh.ErreurPersonnel as e:
            message(self.message, str(e), True)
            return False
        self.rafraichir()
        self.nouveau()
        self.fiche.hide()
        message(self.message, f"حُذف ملف «{nom}».")
        return True

    def dialogue_depart(self) -> None:
        d = DialogueDepart(self.titre.text(), self)
        if d.exec() == QDialog.Accepted:
            try:
                le = d.le.iso()
            except ValueError:
                message(self.message, "التاريخ غير صحيح.", True)
                return
            self.depart(d.statut.currentData(), le, d.remarque.text())

    def depart(self, statut: str, le: str, remarque: str = "") -> bool:
        try:
            rh.depart(self.f.conn, self.pid, statut, le, remarque)
        except rh.ErreurPersonnel as e:
            message(self.message, str(e), True)
            return False
        pid = self.pid
        self.rafraichir()
        self.afficher(pid)
        if self.vue.isVisible():
            self.afficher_vue()
        message(self.message, f"سُجّلت المغادرة ({rh.STATUTS[statut]}). الملف يبقى محفوظاً في البرنامج.")
        return True

    def reintegrer(self) -> None:
        try:
            rh.reintegrer(self.f.conn, self.pid)
        except rh.ErreurPersonnel as e:
            message(self.message, str(e), True)
            return
        pid = self.pid
        self.rafraichir()
        self.afficher(pid)
        message(self.message, "أُرجع الموظف إلى لائحة العاملين.")


class DialogueImportRH(QDialog):
    """مراجعة نتيجة الاستيراد من ملف XML قبل الاعتماد: سطر لكل موظف مع ما سيُضاف أو يُغيَّر."""

    ETATS = {"nouveau": "جديد", "maj": "تحديث", "identique": "دون تغيير", "ignore": "لا يُستورد",
             "erreur": "يحتاج تصحيحاً"}

    def __init__(self, props: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("مراجعة استيراد الموظفين")
        self.setLayoutDirection(Qt.RightToLeft)
        self.resize(900, 520)
        self.props = props
        v = QVBoxLayout(self)
        n = {k: sum(p.etat == k for p in props) for k in self.ETATS}
        resume = QLabel("   ·   ".join(f"{lib}: {n[k]}" for k, lib in self.ETATS.items() if n[k]) +
                        "\nلا شيء يُحذف. القيم المدخلة سابقاً لا تُمحى بخانة فارغة، والاسمان لا يُغيَّران عند "
                        "موظف مسجل.")
        resume.setWordWrap(True)
        v.addWidget(resume)
        self.table = tableau(["اعتماد", "الموظف", "الحالة", "التفاصيل"], etirer=3)
        self.table.setRowCount(len(props))
        self.cases: list[QCheckBox | None] = []
        for i, p in enumerate(props):
            if p.etat in ("nouveau", "maj"):
                c = QCheckBox()
                c.setChecked(True)
                self.table.setCellWidget(i, 0, c)
                self.cases.append(c)
            else:
                self.cases.append(None)
            self.table.setItem(i, 1, cellule(p.agent.nom))
            self.table.setItem(i, 2, cellule(self.ETATS[p.etat]))
            if p.etat == "nouveau":
                det = "يُضاف بـ " + str(len(p.changements)) + " معلومة."
            elif p.etat == "maj":
                det = "؛ ".join(f"{lib}: {a or '—'} ← {b}" for lib, a, b in p.changements)
            else:
                det = p.raison
            if p.agent.notes:
                det = (det + " " if det else "") + " ".join(p.agent.notes)
            it = cellule(det)
            it.setToolTip("\n".join(f"{lib}: {a or '—'} ← {b}" for lib, a, b in p.changements) or det)
            self.table.setItem(i, 3, it)
        v.addWidget(self.table, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("اعتماد المحدد")
        bb.button(QDialogButtonBox.Cancel).setText("إلغاء")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    def choisies(self) -> list:
        return [p for p, c in zip(self.props, self.cases) if c is not None and c.isChecked()]
