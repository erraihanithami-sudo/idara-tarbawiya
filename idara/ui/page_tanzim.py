"""التنظيم التربوي (تحت «التدبير التربوي»): معطيات الأطر في صفحة واحدة، وزر توليد الوثيقة على نموذج المدير."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from idara.services import bureautique
from idara.services import personnel as rh
from idara.services import etablissement as et_srv
from idara.services import tanzim as tz
from idara.services import textes as tx
from idara.ui.composants import carte
from idara.ui.formulaires import champ
from idara.ui.page_pedagogie import _grille, _page
from idara.ui.saisie import cellule, message, tableau


STYLE_ISNAD = """
QFrame#tuileChiffre { background: #EFF6FF; border: 1px solid #DBEAFE; border-radius: 14px; }
QLabel#libChiffre { color: #1E3A8A; font-weight: 700; background: transparent; }
QLabel#valChiffre { color: #1D4ED8; font-size: 22pt; font-weight: 800; background: transparent; }
QFrame#ligneIsnad { background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 12px; }
QLabel#nomIsnad { color: #0F172A; font-weight: 800; font-size: 11.5pt; background: transparent; }
QLabel#infoIsnad { color: #475569; background: transparent; }
QLabel#puceClasse { background: #2563EB; color: white; border-radius: 9px; padding: 5px 12px; font-weight: 800; }
QLabel#puceVide { background: #FEF3C7; color: #92400E; border-radius: 9px; padding: 5px 12px; font-weight: 700; }
"""


def tuile_chiffre(libelle: str) -> tuple[QFrame, QLabel]:
    """بطاقة عدد على نموذج المدير: عنوان صغير وعدد كبير على خلفية زرقاء فاتحة."""
    f = QFrame()
    f.setObjectName("tuileChiffre")
    v = QVBoxLayout(f)
    v.setContentsMargins(20, 14, 20, 14)
    v.setSpacing(4)
    lib = QLabel(libelle)
    lib.setObjectName("libChiffre")
    val = QLabel("0")
    val.setObjectName("valChiffre")
    v.addWidget(lib)
    v.addWidget(val)
    return f, val


def _d(v) -> str:
    return tx.date_chiffres(v) if v else "—"


def _note(p: rh.Personnel) -> str:
    if p.sans_inspection:
        return "لم يُفتَّش بعد"
    if p.note_inspection in (None, ""):
        return "—"
    return f"{float(p.note_inspection):g} ({_d(p.date_inspection)}) · {p.inspecteur or '—'}"


class PageTanzim(QWidget):
    def __init__(self, fenetre):
        super().__init__()
        self.f = fenetre
        racine, self.message = _page("التنظيم التربوي",
                                     "معطيات الأطر للموسم الدراسي كما في نموذج «التنظيم التربوي». تُدخل وتُصحح في "
                                     "«الموارد البشرية ← معلومات الأطر»؛ والبنية التربوية تُحسب من لوائح مسار.")
        self.setLayout(racine)

        c, v = carte("المفتشون التربويون")
        self.insp = {k: champ("اسم المفتش(ة)") for k in tz.INSPECTEURS}
        v.addLayout(_grille([(lib, self.insp[k]) for k, lib in tz.INSPECTEURS.items()]))
        b = QPushButton("حفظ المفتشين")
        b.setObjectName("principal")
        b.clicked.connect(lambda: self.enregistrer_inspecteurs())
        v.addWidget(b)
        racine.addWidget(c)
        # توجيه المدير 2026-11-23: الإدخال في نافذة منبثقة
        from idara.ui.vitrine import bouton_lanceur, en_fenetre
        self.fiche_insp = en_fenetre(self, c, "المفتشون التربويون", "", 820, ("enregistrer_inspecteurs",))
        racine.addWidget(bouton_lanceur("المفتشون التربويون", lambda: self.fiche_insp.ouvrir(), "#6A1B9A",
                                        "modifier"))

        # ---- إسناد الأقسام والمستويات للأساتذة (مظهر نموذج المدير 2026-11-29) ----
        self.zone_isnad = QWidget()
        self.zone_isnad.setStyleSheet(STYLE_ISNAD)
        zi = QVBoxLayout(self.zone_isnad)
        zi.setContentsMargins(0, 0, 0, 0)
        zi.setSpacing(14)
        g = QGridLayout()
        g.setSpacing(14)
        self.chiffres = {}
        for n, (k, lib) in enumerate((("enseignants", "الأساتذة"), ("niveaux", "المستويات"),
                                      ("classes", "الأقسام"), ("eleves", "التلاميذ"))):
            t, val = tuile_chiffre(lib)
            self.chiffres[k] = val
            g.addWidget(t, 0, n)
        zi.addLayout(g)
        c, v = carte("الأقسام والمستويات المسندة")
        aide = QLabel("يمكن أن يُسند للأستاذ الواحد أكثر من قسم وأكثر من مستوى. الإسناد يُعدَّل من ملف الأستاذ، "
                      "فيظهر في لوائح التلاميذ وبطاقة الأستاذ واستعمالات الزمن.")
        aide.setObjectName("etiquette")
        aide.setWordWrap(True)
        v.addWidget(aide)
        self.lignes_isnad = QVBoxLayout()
        self.lignes_isnad.setSpacing(10)
        v.addLayout(self.lignes_isnad)
        zi.addWidget(c)
        racine.addWidget(self.zone_isnad)

        self.tables = {}
        for cle, titre, cols in (
                ("administration", "هيئة الإدارة التربوية",
                 ["الاسم الكامل", "رقم التأجير", "تاريخ التوظيف", "تاريخ المهمة الحالية", "تاريخ الالتحاق"]),
                ("assistants", "المساعدون التربويون", ["الاسم الكامل", "رقم البطاقة الوطنية", "تاريخ الالتحاق"]),
                ("structure", "البنية التربوية", ["المستوى", "عدد الأفواج", "التلاميذ بكل فوج", "المجموع", "المعدل"]),
                ("enseignants", "هيئة التدريس",
                 ["الوحدة", "الاسم", "رقم التأجير", "التوظيف", "الالتحاق", "الدرجة", "الرتبة", "آخر تفتيش",
                  "المادة (TaRL / إرساء)", "الأقسام", "عدد"]),
                ("charges_in", "الأساتذة المكلفون بالمؤسسة",
                 ["الوحدة", "الاسم", "رقم التأجير", "المؤسسة الأصلية", "تاريخ التكليف", "الدرجة", "الرتبة",
                  "آخر تفتيش", "الأقسام"]),
                ("charges_out", "الأساتذة المكلفون خارج المؤسسة",
                 ["الوحدة", "الاسم", "رقم التأجير", "مؤسسة التكليف", "تاريخ التكليف", "الدرجة", "الرتبة",
                  "آخر تفتيش"])):
            c, v = carte(titre)
            t = tableau(cols, etirer=1 if cle != "structure" else 2)
            t.setWordWrap(True)
            v.addWidget(t)
            self.tables[cle] = t
            racine.addWidget(c)

        c, v = carte("الوثيقة")
        self.l_manquants = QLabel()
        self.l_manquants.setObjectName("erreur")
        self.l_manquants.setWordWrap(True)
        v.addWidget(self.l_manquants)
        self.b_generer = QPushButton("توليد وثيقة التنظيم التربوي")
        self.b_generer.setObjectName("principal")
        self.b_generer.clicked.connect(lambda: self.generer())
        v.addWidget(self.b_generer)
        racine.addWidget(c)
        racine.addStretch()

    def _remplir(self, cle: str, lignes: list[list[str]]) -> None:
        t = self.tables[cle]
        t.setRowCount(len(lignes))
        for i, l in enumerate(lignes):
            for j, x in enumerate(l):
                t.setItem(i, j, cellule(x or "—"))
        t.setMinimumHeight(min(420, 60 + 34 * max(1, len(lignes))))
        t.resizeRowsToContents()

    def rafraichir(self) -> None:
        conn = self.f.conn
        groupe = et_srv.est_groupe(conn)   # مؤسسة مستقلة: لا عمود للوحدة (قرار المدير 2026-11-07)
        for cle in ("enseignants", "charges_in", "charges_out"):
            self.tables[cle].setColumnHidden(0, not groupe)
        for k, v in tz.inspecteurs(conn).items():
            self.insp[k].setText(v)
        d = tz.donnees(conn)
        nom = lambda p: f"{p.prenom_ar} {p.nom_ar}"  # noqa: E731
        self._remplir("administration", [[nom(p), p.ppr, _d(p.date_recrutement), _d(p.date_fonction),
                                          _d(p.date_affectation)]
                                         for p in d["administration"]])
        self._remplir("assistants", [[nom(p), p.cin, _d(p.date_affectation)] for p in d["assistants"]])
        self._remplir("structure", [[s["libelle"], str(len(s["groupes"])),
                                     " · ".join(f"{c}: {n}" for c, n in s["groupes"]), str(s["total"]),
                                     f"{s['moyenne']:g}" if s["moyenne"] is not None else ""]
                                    for s in d["structure"]])

        def classes(p):
            e = rh.enseignement(conn, p)
            return " / ".join(e["classes"]) or p.niveau_enseigne, e["nb_eleves"]

        lignes = []
        for p in d["enseignants"]:
            cl, nb = classes(p)
            lignes.append([p.unite, nom(p), p.ppr, _d(p.date_recrutement), _d(p.date_affectation),
                           f"{rh.grade_court(p.grade) or '—'} ({_d(p.date_grade)})",
                           f"{p.echelon or '—'} ({_d(p.date_echelon)})", _note(p),
                           f"{p.matiere_tarl or p.matiere or '—'} / {p.matiere or '—'}",
                           f"{p.classes_tarl or cl or '—'} / {cl or '—'}", str(nb if nb is not None else "")])
        self._remplir("enseignants", lignes)
        self._remplir_isnad(d["enseignants"] + d["charges_in"])
        self._remplir("charges_in", [[p.unite, nom(p), p.ppr, p.etab_charge, _d(p.date_charge),
                                      f"{rh.grade_court(p.grade) or '—'} ({_d(p.date_grade)})",
                                      f"{p.echelon or '—'} ({_d(p.date_echelon)})", _note(p), classes(p)[0]]
                                     for p in d["charges_in"]])
        self._remplir("charges_out", [[p.unite, nom(p), p.ppr, p.etab_charge, _d(p.date_charge),
                                       f"{rh.grade_court(p.grade) or '—'} ({_d(p.date_grade)})",
                                       f"{p.echelon or '—'} ({_d(p.date_echelon)})", _note(p)]
                                      for p in d["charges_out"]])
        m = tz.manquants(conn)
        self.l_manquants.setText("لا تُولَّد الوثيقة قبل إكمال المعطيات التالية:\n• " + "\n• ".join(m) if m else "")
        self.l_manquants.setVisible(bool(m))
        self.b_generer.setEnabled(not m)

    def _remplir_isnad(self, profs: list) -> None:
        from idara.ui import vue_eleve as vu
        conn = self.f.conn
        vu.vider(self.lignes_isnad)
        classes = conn.execute("SELECT COUNT(*) FROM classe c JOIN annee_scolaire a ON a.id=c.annee_id "
                               "WHERE a.est_courante=1").fetchone()[0]
        eleves = conn.execute("SELECT COUNT(*) FROM inscription i JOIN annee_scolaire a ON a.id=i.annee_id "
                              "WHERE a.est_courante=1 AND i.statut IN ('inscrit','arrive')").fetchone()[0]
        niveaux = conn.execute("SELECT COUNT(DISTINCT i.niveau_id) FROM inscription i JOIN annee_scolaire a "
                               "ON a.id=i.annee_id WHERE a.est_courante=1 AND i.niveau_id IS NOT NULL").fetchone()[0]
        for k, n in (("enseignants", len(profs)), ("niveaux", niveaux), ("classes", classes), ("eleves", eleves)):
            self.chiffres[k].setText(str(n))
        self.boutons_isnad: dict[int, QPushButton] = {}
        for p in profs:
            e = rh.enseignement(conn, p)
            f = QFrame()
            f.setObjectName("ligneIsnad")
            h = QHBoxLayout(f)
            h.setContentsMargins(16, 10, 16, 10)
            h.setSpacing(10)
            v = QVBoxLayout()
            v.setSpacing(2)
            n = QLabel(f"{p.prenom_ar} {p.nom_ar}")
            n.setObjectName("nomIsnad")
            i = QLabel(" · ".join(x for x in (e["niveau"] or "", f"{e['nb_eleves']} تلميذاً"
                                              if e["nb_eleves"] not in (None, "") else "", p.matiere or "") if x))
            i.setObjectName("infoIsnad")
            i.setWordWrap(True)
            v.addWidget(n)
            v.addWidget(i)
            h.addLayout(v, 1)
            for code in e["classes"]:
                c = QLabel(code)
                c.setObjectName("puceClasse")
                h.addWidget(c)
            if not e["classes"]:
                c = QLabel("دون قسم مسند" if not p.niveau_enseigne else "إسناد يدوي")
                c.setObjectName("puceVide")
                h.addWidget(c)
            b = QPushButton("تعديل الإسناد")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, pid=p.id: self.modifier_isnad(pid))
            self.boutons_isnad[p.id] = b
            h.addWidget(b)
            self.lignes_isnad.addWidget(f)
        if not profs:
            self.lignes_isnad.addWidget(vu.etat_vide("personnes", "لا أساتذة مسجلون",
                                                     "يُضاف الأساتذة من «الموارد البشرية»"))

    def modifier_isnad(self, pid: int):
        """ملف الأستاذ في نافذته (الإسناد في قسم «التدريس»)."""
        self.f.aller_a("الموارد البشرية")
        return self.f.page_rh.ouvrir_fiche(pid)

    def enregistrer_inspecteurs(self) -> bool:
        try:
            tz.definir_inspecteurs(self.f.conn, {k: w.text() for k, w in self.insp.items()})
        except tz.ErreurTanzim as e:
            message(self.message, str(e), True)
            return False
        message(self.message, "حُفظ المفتشون.")
        return True

    def generer(self) -> Path | None:
        try:
            p = tz.generer(self.f.conn, self.f.dossier)
        except tz.ErreurTanzim as e:
            message(self.message, str(e), True)
            return None
        message(self.message, f"وُلّدت الوثيقة: {p.name}")
        try:
            bureautique.ouvrir(p)
        except Exception:  # noqa: BLE001 — الفتح اختياري
            pass
        return p
