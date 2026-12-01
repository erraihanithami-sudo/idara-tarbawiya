"""الإنذار المبكر للهدر المدرسي (طلب المدير 2026-12-01، فكرة مأخوذة من Le Gestionnaire 1.9.8 ومبرمجة بطريقتنا).

لكل تلميذ متمدرس في السنة الجارية تُجمع إشارات من معطيات البرنامج القائمة، دون أي افتراض:
- الغياب: أيام الغياب المسجلة للتلميذ (نافذة «تسجيل غياب تلميذ»): شهر واحد بـ 5 أيام فأكثر، أو مجموع 10 أيام.
- التأخر الدراسي: سن التلميذ في 31 دجنبر من بداية السنة أكبر بسنتين فأكثر من السن النظامي لمستواه
  (6 سنوات في الأول ابتدائي، و4 في الأولى أولي).
- التكرار: نفس المستوى في السنة السابقة.
- السلوك: ملاحظتان فأكثر هذه السنة.
- التعثر: آخر رائز (البعدي وإلا القبلي) دون المستوى المتوقع في مادتين فأكثر.

الغياب يُحسب بنقطتين وباقي الإشارات بنقطة: 3 فأكثر خطر مرتفع، 2 خطر متوسط، 1 للمتابعة.
النتيجة تنبيه للمدير وليست حكماً: لا يُطبع الاسم إلا في لائحة يطلبها المدير.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from idara.data.dossier import DossierDonnees
from idara.data.journal import journaliser
from idara.services import textes as tx

SEUIL_MOIS = 5
SEUIL_CUMUL = 10
SEUIL_RETARD = 2
SEUIL_OBS = 2
AGE_NORMAL = {"PS1": 4, "PS2": 5, "1AP": 6, "2AP": 7, "3AP": 8, "4AP": 9, "5AP": 10, "6AP": 11}
NIVEAUX_RISQUE = {"eleve": "خطر مرتفع", "moyen": "خطر متوسط", "suivi": "للمتابعة"}


class ErreurInzar(ValueError):
    pass


@dataclass
class Signal:
    cle: str          # absence, retard, redoublement, comportement, tarl
    texte: str
    poids: int = 1


@dataclass
class EleveARisque:
    eleve_id: int
    nom: str
    classe: str
    sexe: str
    signaux: list[Signal] = field(default_factory=list)

    @property
    def score(self) -> int:
        return sum(s.poids for s in self.signaux)

    @property
    def niveau(self) -> str:
        return "eleve" if self.score >= 3 else "moyen" if self.score == 2 else "suivi"


def _annee(conn) -> sqlite3.Row:
    a = conn.execute("SELECT id, libelle FROM annee_scolaire WHERE est_courante=1").fetchone()
    if a is None:
        raise ErreurInzar("لا سنة دراسية جارية.")
    return a


# ---------- غياب التلميذ ----------

def enregistrer_absence(conn: sqlite3.Connection, eleve_id: int, mois: str, jours) -> None:
    """أيام غياب التلميذ في شهر (YYYY-MM). صفر أو فراغ يحذف السطر."""
    a = _annee(conn)
    try:
        j = float(str(jours).replace(",", ".")) if str(jours).strip() else 0.0
    except ValueError:
        raise ErreurInzar("عدد أيام الغياب يجب أن يكون رقماً.") from None
    if j < 0 or j > 31:
        raise ErreurInzar("عدد أيام الغياب بين 0 و31.")
    if len(mois) != 7 or mois[4] != "-":
        raise ErreurInzar("اختر الشهر.")
    if conn.execute("SELECT 1 FROM inscription WHERE eleve_id=? AND annee_id=?", (eleve_id, a["id"])).fetchone() is None:
        raise ErreurInzar("التلميذ غير مسجل في السنة الجارية.")
    with conn:
        conn.execute("DELETE FROM absence_eleve WHERE eleve_id=? AND annee_id=? AND mois=?", (eleve_id, a["id"], mois))
        if j > 0:
            conn.execute("INSERT INTO absence_eleve(eleve_id, annee_id, mois, jours) VALUES (?,?,?,?)",
                         (eleve_id, a["id"], mois, j))
    journaliser(conn, "modification", "absence_eleve", eleve_id, f"{mois}: {j:g}")


def absences(conn: sqlite3.Connection, eleve_id: int) -> list[tuple[str, float]]:
    a = _annee(conn)
    return [(r[0], r[1]) for r in conn.execute(
        "SELECT mois, jours FROM absence_eleve WHERE eleve_id=? AND annee_id=? ORDER BY mois", (eleve_id, a["id"]))]


def _jours(v: float) -> str:
    v = int(v) if float(v).is_integer() else v
    return f"{v:g} " + ("يوم" if v == 1 else "يومان" if v == 2 else "أيام" if 3 <= v <= 10 else "يوماً")


def _ans(n: int) -> str:
    return f"{n} " + ("سنوات" if 3 <= n <= 10 else "سنة")


# ---------- الحساب ----------

def _age_31dec(naissance: str | None, annee_debut: int) -> int | None:
    if not naissance:
        return None
    try:
        y, m, d = (int(x) for x in naissance[:10].split("-"))
    except ValueError:
        return None
    return annee_debut - y   # في 31 دجنبر من سنة بداية الموسم


def analyser(conn: sqlite3.Connection) -> list[EleveARisque]:
    """كل التلاميذ الذين لهم إشارة واحدة على الأقل، الأعلى خطراً أولاً."""
    a = _annee(conn)
    aid, lib = a["id"], a["libelle"]
    debut = int(lib[:4])
    prec = conn.execute("SELECT id FROM annee_scolaire WHERE libelle=?", (f"{debut - 1}/{debut}",)).fetchone()
    eleves = conn.execute(
        "SELECT e.id, e.nom_ar, e.prenom_ar, e.sexe, e.date_naissance, e.code_massar, c.code AS classe, "
        "n.code AS niveau, i.niveau_id FROM inscription i JOIN eleve e ON e.id=i.eleve_id "
        "LEFT JOIN classe c ON c.id=i.classe_id LEFT JOIN niveau n ON n.id=i.niveau_id "
        "WHERE i.annee_id=? AND i.statut IN ('inscrit','arrive')", (aid,)).fetchall()
    abs_: dict[int, list[tuple[str, float]]] = {}
    for r in conn.execute("SELECT eleve_id, mois, jours FROM absence_eleve WHERE annee_id=?", (aid,)):
        abs_.setdefault(r[0], []).append((r[1], r[2]))
    obs = dict(conn.execute("SELECT eleve_id, COUNT(*) FROM observation_comportement WHERE annee_id=? "
                            "GROUP BY eleve_id", (aid,)).fetchall())
    redoub: set[int] = set()
    if prec is not None:
        redoub = {r[0] for r in conn.execute(
            "SELECT i.eleve_id FROM inscription i JOIN inscription p ON p.eleve_id=i.eleve_id AND p.annee_id=? "
            "WHERE i.annee_id=? AND i.niveau_id IS NOT NULL AND i.niveau_id = p.niveau_id", (prec[0], aid))}
    tarl = _tarl(conn, lib)
    res: list[EleveARisque] = []
    for e in eleves:
        x = EleveARisque(e["id"], f"{e['prenom_ar']} {e['nom_ar']}", e["classe"] or "", e["sexe"] or "")
        ls = abs_.get(e["id"], [])
        if ls:
            total = sum(j for _, j in ls)
            pire = max(ls, key=lambda t: t[1])
            if pire[1] >= SEUIL_MOIS or total >= SEUIL_CUMUL:
                txt = f"غياب {_jours(total)} هذه السنة"
                if pire[1] >= SEUIL_MOIS:
                    txt += f"، منها {_jours(pire[1])} في {tx.MOIS_AR[int(pire[0][5:]) - 1]}"
                x.signaux.append(Signal("absence", txt, 2))
        age = _age_31dec(e["date_naissance"], debut)
        if age is not None and e["niveau"] in AGE_NORMAL:
            ecart = age - AGE_NORMAL[e["niveau"]]
            if ecart >= SEUIL_RETARD:
                x.signaux.append(Signal("retard", f"تأخر دراسي: {_ans(age)}، والسن النظامي لمستواه "
                                                  f"{_ans(AGE_NORMAL[e['niveau']])}"))
        if e["id"] in redoub:
            x.signaux.append(Signal("redoublement", "مكرر(ة) لمستواه هذه السنة"))
        n = obs.get(e["id"], 0)
        if n >= SEUIL_OBS:
            x.signaux.append(Signal("comportement", f"{n} ملاحظات سلوك هذه السنة"))
        m = tarl.get(e["id"]) or tarl.get(e["code_massar"] or "")
        if m and len(m) >= 2:
            x.signaux.append(Signal("tarl", "دون المستوى المتوقع في الرائز: " + "، ".join(m)))
        if x.signaux:
            res.append(x)
    return sorted(res, key=lambda r: (-r.score, r.classe, r.nom))


_MATIERES = {"ar": "العربية", "fr": "الفرنسية", "ma": "الرياضيات"}


def _tarl(conn, annee: str) -> dict:
    """{eleve_id أو رمز مسار: [المواد دون المتوقع في آخر رائز]}."""
    try:
        from idara.services import tarl as tl
    except ImportError:   # pragma: no cover
        return {}
    par: dict[tuple, dict[str, sqlite3.Row]] = {}
    for r in conn.execute("SELECT n.* FROM niveau_apprentissage n JOIN annee_scolaire a ON a.id=n.annee_id "
                          "WHERE a.libelle=?", (annee,)):
        cle = (r["eleve_id"] or r["code_massar"], r["matiere"])
        if r["epreuve"] == "post" or cle not in par:
            par[cle] = r
    res: dict = {}
    for (cle, mat), r in par.items():
        if not r["niveau"]:
            continue
        att = tl.attendu(conn, annee, r["niveau"], mat)
        if att and tl.rang(mat, r["valeur"]) < tl.rang(mat, att):
            res.setdefault(cle, []).append(_MATIERES.get(mat, mat))
    return res


def resume(conn: sqlite3.Connection) -> dict:
    ls = analyser(conn)
    return {"eleve": sum(1 for x in ls if x.niveau == "eleve"), "moyen": sum(1 for x in ls if x.niveau == "moyen"),
            "suivi": sum(1 for x in ls if x.niveau == "suivi"),
            "absences": conn.execute("SELECT COUNT(DISTINCT eleve_id) FROM absence_eleve WHERE annee_id=?",
                                     (_annee(conn)["id"],)).fetchone()[0]}


def signaux_eleve(conn: sqlite3.Connection, eleve_id: int) -> EleveARisque | None:
    try:
        return next((x for x in analyser(conn) if x.eleve_id == eleve_id), None)
    except ErreurInzar:
        return None


# ---------- اللائحة ----------

def generer_liste(conn: sqlite3.Connection, dossier: DossierDonnees, niveaux=("eleve", "moyen")) -> Path:
    """لائحة التلاميذ المهددين بالانقطاع (Word، أفقي) مع الإشارات وخانة للإجراء المتخذ، وتوقيع المدير."""
    from docx.enum.section import WD_ORIENT
    from docx.shared import Cm

    from idara.services import documents as dc
    from idara.services.docs_association import _cellule, _nouveau, _ombre, para, tableau
    from idara.services.soutien import _entete
    ls = [x for x in analyser(conn) if x.niveau in niveaux]
    if not ls:
        raise ErreurInzar("لا تلاميذ في هذا المستوى من الخطر.")
    a = _annee(conn)
    d = _nouveau()
    s = d.sections[0]
    s.orientation = WD_ORIENT.LANDSCAPE
    s.page_width, s.page_height = s.page_height, s.page_width
    s.left_margin = s.right_margin = Cm(1.2)
    s.top_margin = s.bottom_margin = Cm(1.0)
    _entete(d, conn, dossier, "لائحة التلاميذ المهددين بالانقطاع عن الدراسة",
            f"الموسم الدراسي {a['libelle']} · الوضعية في {datetime.now():%d/%m/%Y}")
    cols = ["ر.ت", "الاسم الكامل", "القسم", "درجة الخطر", "الإشارات", "الإجراء المتخذ"]
    t = tableau(d, 1 + len(ls), len(cols), largeurs=[1.0, 4.8, 2.0, 2.6, 10.0, 6.0])
    for j, c in enumerate(cols):
        _cellule(t.cell(0, j), c, gras=True, taille=10)
        _ombre(t.cell(0, j), "E7E8F8")
    for i, x in enumerate(ls, start=1):
        for j, v in enumerate([str(i), x.nom, x.classe, NIVEAUX_RISQUE[x.niveau],
                               "؛ ".join(s.texte for s in x.signaux), ""]):
            _cellule(t.cell(i, j), v, taille=9.5, centre=j not in (1, 4))
    c = dc.champs_communs(conn)
    para(d, apres=8)
    para(d, f"حرر ب{c['ville']} في: {tx.date_chiffres(datetime.now().date().isoformat())}", taille=12, apres=4)
    para(d, f"توقيع {c['mudir_moassasa']}", gras=True, taille=13)
    rep = dossier.archives / a["libelle"].replace("/", "-") / "الإنذار المبكر"
    rep.mkdir(parents=True, exist_ok=True)
    chemin = rep / f"{datetime.now():%Y%m%d_%H%M%S}_التلاميذ المهددون بالانقطاع.docx"
    d.save(chemin)
    return chemin
