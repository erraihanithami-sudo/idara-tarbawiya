"""ملف الموظفين: الإدخال مرة واحدة، ومنه تُملأ وثائق الرخص ومحضر الاستئناف ومحضر التسليم.

المدير موظف كباقي الموظفين، لكن تعيينه وتغييره يمرّان عبر «إعداد المؤسسة» (سجل المديرين المتعاقبين).
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass, field, fields
from datetime import date

from idara.services import annee as annee_srv
from idara.services import textes as tx
from idara.services.massar import niveaux_du_code_classe, normaliser

CATEGORIES = {"enseignant": ("أستاذ", "أستاذة", "الأساتذة"),
              "educatrice": ("مربي التعليم الأولي", "مربية التعليم الأولي", "المربيات والمربون"),
              "assistant": ("مساعد تربوي", "مساعدة تربوية", "المساعدون التربويون"),
              "gardien": ("حارس", "حارسة", "الحراس"),
              "proprete": ("عون نظافة", "عونة نظافة", "أعوان النظافة"),
              "autre": ("موظف", "موظفة", "آخرون"),
              "directeur": ("المدير", "المديرة", "الإدارة")}
STATUTS = {"actif": "في العمل", "retraite": "متقاعد(ة)", "mute": "منتقل(ة)", "autre": "مغادر(ة) لسبب آخر"}
# الحقول ذات القيم المتكررة: تُقترح من القيم المدخلة سابقاً (لا قوائم رسمية مفترضة)
CHAMPS_SUGGERES = ("cycle",)
# قرار المدير (2026-11-03): المهمة من قائمة ثابتة
FONCTIONS = ("التدريس", "الإدارة")


# التنظيم التربوي (نموذج المدير 2026-11-03)
# الدرجة الأولى لأساتذة التعليم الابتدائي حتى الرتبة 13 (المرسوم 2.24.140، المادة 49 والجدول الملحق)
ECHELONS = tuple(str(i) for i in range(1, 14)) + ("الاستثنائية",)
SITUATIONS = {"normal": "يعمل بالمؤسسة", "charge_in": "مكلف(ة) بالمؤسسة (من مؤسسة أخرى)",
              "charge_out": "مكلف(ة) خارج المؤسسة"}
JOURS = ("الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت")
DATES_TANZIM = (("date_grade", "تاريخ الدرجة"), ("date_echelon", "تاريخ الرتبة"),
                ("date_inspection", "تاريخ آخر تفتيش"), ("date_fonction", "تاريخ المهمة الحالية"),
                ("date_charge", "تاريخ التكليف"))


def fonction_par_defaut(categorie: str) -> str:
    return {"enseignant": "التدريس", "educatrice": "التدريس", "directeur": "الإدارة",
            "administratif": "الإدارة"}.get(categorie, "")
# قرار المدير (2026-11-01): الإطار والدرجة من قوائم ثابتة
CADRES = ("أستاذ(ة) التعليم الابتدائي", "متصرف(ة) تربوي(ة)")
GRADES = ("الدرجة الأولى", "الدرجة الثانية", "الدرجة الممتازة")


def cadre_accorde(cadre: str, sexe: str) -> str:
    """«أستاذ(ة) التعليم الابتدائي» ← «أستاذة التعليم الابتدائي» حسب النوع (للوثائق)."""
    if sexe == "F":
        return cadre.replace("(ة)", "ة")
    return cadre.replace("(ة)", "")


def grade_court(grade: str) -> str:
    """«الدرجة الأولى» ← «الأولى» (النماذج تكتب «الدرجة: ...»)."""
    return grade.removeprefix("الدرجة ").strip()
# قرار المدير (2026-11-01): مادة التدريس من قائمة ثابتة
MATIERES = ("عربية", "فرنسية", "مزدوجة", "أمازيغية")

_CIN = re.compile(r"^[A-Z]{1,2}[0-9]{1,8}$")
_TEL = re.compile(r"^(\+212|0)[5-7][0-9]{8}$")


DATES_CARRIERE = (("date_naissance", "تاريخ الازدياد"), ("date_recrutement", "تاريخ التوظيف"),
                  ("date_affectation_academie", "تاريخ التعيين بالأكاديمية"),
                  ("date_affectation_direction", "تاريخ التعيين بالمديرية الإقليمية"),
                  ("date_affectation", "تاريخ التعيين بالمؤسسة"))


# قرار المدير (2026-11-01): من عُيّن بمديرية قبل إحداث الأكاديميات، تاريخ تعيينه بالأكاديمية هو 01/09/2002.
DATE_REFERENCE_ACADEMIES = "2002-09-01"


def annees_entre(debut: date, fin: date) -> int:
    """عدد السنوات الكاملة."""
    return fin.year - debut.year - ((fin.month, fin.day) < (debut.month, debut.day))


class ErreurPersonnel(ValueError):
    """رسالة موجهة للمدير بالعربية."""


def libelle_categorie(categorie: str, sexe: str = "M") -> str:
    m, f, _ = CATEGORIES.get(categorie, CATEGORIES["autre"])
    return f if sexe == "F" else m


@dataclass
class Personnel:
    nom_ar: str = ""
    prenom_ar: str = ""
    sexe: str = ""
    categorie: str = "enseignant"
    nom_fr: str = ""
    prenom_fr: str = ""
    ppr: str = ""
    cin: str = ""
    cadre: str = ""
    grade: str = ""
    fonction: str = ""
    cycle: str = ""
    matiere: str = ""
    niveau_enseigne: str = ""
    nb_eleves: int | None = None
    heures_hebdo: int | None = None
    adresse: str = ""
    telephone: str = ""
    unite: str = ""
    date_affectation: str = ""            # التعيين بالمؤسسة
    date_naissance: str = ""
    date_recrutement: str = ""            # التوظيف
    date_affectation_academie: str = ""
    date_affectation_direction: str = ""  # المديرية الإقليمية
    statut: str = "actif"
    date_depart: str = ""
    dossier_disponible: bool = False
    remarques: str = ""
    exemption_fa: str = ""        # agrege | doctorat
    date_exemption_fa: str = ""   # تاريخ الحصول على الدكتوراه
    # التنظيم التربوي
    date_grade: str = ""
    echelon: str = ""             # الرتبة
    date_echelon: str = ""
    note_inspection: float | str | None = None
    date_inspection: str = ""
    inspecteur: str = ""          # المفتش(ة) الذي منح النقطة
    sans_inspection: bool = False  # لم يخضع للتفتيش بعد
    date_fonction: str = ""       # تاريخ المهمة الحالية
    repos_matin: str = ""         # نصف يوم العطلة الأسبوعية صباحاً
    repos_soir: str = ""
    situation: str = "normal"
    etab_charge: str = ""
    date_charge: str = ""
    matiere_tarl: str = ""
    classes_tarl: str = ""
    id: int | None = None
    classes: list[int] = field(default_factory=list)   # أقسام السنة الجارية

    def nettoyer(self) -> None:
        for f in fields(self):
            v = getattr(self, f.name)
            if isinstance(v, str):
                setattr(self, f.name, " ".join(v.split()))
        self.ppr = self.ppr.replace(" ", "")
        self.cin = self.cin.replace(" ", "").upper()
        self.telephone = re.sub(r"[\s.\-]", "", self.telephone)

    def valider(self) -> None:
        self.nettoyer()
        manquants = [lib for k, lib in (("nom_ar", "النسب"), ("prenom_ar", "الاسم"), ("sexe", "النوع"))
                     if not getattr(self, k)]
        if manquants:
            raise ErreurPersonnel("حقول إجبارية فارغة: " + "، ".join(manquants))
        if self.sexe not in ("M", "F"):
            raise ErreurPersonnel("النوع غير صحيح.")
        if self.categorie not in CATEGORIES:
            raise ErreurPersonnel("الفئة غير صحيحة.")
        if self.ppr and not self.ppr.isdigit():
            raise ErreurPersonnel("رقم التأجير يتكون من أرقام فقط.")
        if self.cin and not _CIN.match(self.cin):
            raise ErreurPersonnel("رقم البطاقة الوطنية غير صحيح (حرف أو حرفان ثم أرقام، مثال: AB123456).")
        if self.telephone and not _TEL.match(self.telephone):
            raise ErreurPersonnel("رقم الهاتف غير صحيح (مثال: 0612345678).")
        for k, lib in (("nb_eleves", "عدد التلاميذ"), ("heures_hebdo", "ساعات العمل")):
            v = getattr(self, k)
            if v in ("", None):
                setattr(self, k, None)
                continue
            try:
                v = int(v)
            except (TypeError, ValueError):
                raise ErreurPersonnel(f"{lib}: عدد صحيح فقط.") from None
            if v < 0 or (k == "heures_hebdo" and v > 60):
                raise ErreurPersonnel(f"{lib}: قيمة غير معقولة.")
            setattr(self, k, v)
        if self.note_inspection in ("", None):
            self.note_inspection = None
        else:
            try:
                self.note_inspection = round(float(str(self.note_inspection).replace(",", ".")), 2)
            except ValueError:
                raise ErreurPersonnel("نقطة التفتيش: عدد بين 0 و20.") from None
            if not 0 <= self.note_inspection <= 20:
                raise ErreurPersonnel("نقطة التفتيش: عدد بين 0 و20.")
        if self.sans_inspection:
            self.note_inspection, self.date_inspection, self.inspecteur = None, "", ""
        if self.echelon and self.echelon not in ECHELONS:
            raise ErreurPersonnel("الرتبة: اختر من القائمة.")
        # الرتب حسب الدرجة (المرسوم 2.24.140): الثانية حتى 10 والاستثنائية، الأولى حتى 13، الممتازة حتى 8
        maxi = {"الدرجة الثانية": 10, "الدرجة الأولى": 13, "الدرجة الممتازة": 8}.get(self.grade)
        if self.echelon and maxi and self.echelon.isdigit() and int(self.echelon) > maxi:
            raise ErreurPersonnel(f"الرتبة: {self.grade} لا تتجاوز الرتبة {maxi}.")
        if self.echelon == "الاستثنائية" and self.grade == "الدرجة الممتازة":
            raise ErreurPersonnel("الرتبة: لا رتبة استثنائية في الدرجة الممتازة.")
        if self.situation not in SITUATIONS:
            raise ErreurPersonnel("وضعية التكليف غير صحيحة.")
        if self.situation == "normal":
            self.etab_charge, self.date_charge = "", ""
        for k in ("repos_matin", "repos_soir"):
            if getattr(self, k) and getattr(self, k) not in JOURS:
                raise ErreurPersonnel("أنصاف أيام العطلة الأسبوعية: اختر اليوم من القائمة.")
        if self.matiere_tarl and self.matiere_tarl not in MATIERES:
            raise ErreurPersonnel("مادة فترة الدعم: اختر من القائمة (" + "، ".join(MATIERES) + ").")
        d = {}
        for k, lib in DATES_CARRIERE + DATES_TANZIM + (("date_depart", "تاريخ المغادرة"),):
            v = getattr(self, k)
            if v:
                try:
                    d[k] = date.fromisoformat(v)
                except ValueError:
                    raise ErreurPersonnel(f"{lib} غير صحيح.") from None
                if d[k] > date.today() and k != "date_depart":
                    raise ErreurPersonnel(f"{lib} في المستقبل.")
        ref = date.fromisoformat(DATE_REFERENCE_ACADEMIES)
        dr, ac = d.get("date_affectation_direction"), d.get("date_affectation_academie")
        if dr and dr < ref:
            if ac and ac != ref:
                raise ErreurPersonnel("عُيّن بالمديرية قبل إحداث الأكاديميات: تاريخ التعيين بالأكاديمية "
                                      "هو التاريخ المرجعي 01/09/2002.")
            d["date_affectation_academie"] = ref
            self.date_affectation_academie = DATE_REFERENCE_ACADEMIES
        elif ac:
            if ac < ref:
                raise ErreurPersonnel("تاريخ التعيين بالأكاديمية قبل إحداث الأكاديميات (01/09/2002).")
            if dr and ac > dr:
                raise ErreurPersonnel("تاريخ التعيين بالأكاديمية بعد تاريخ التعيين بالمديرية الإقليمية.")
        n, r = d.get("date_naissance"), d.get("date_recrutement")
        if n and annees_entre(n, date.today()) < 18:
            raise ErreurPersonnel("تاريخ الازدياد غير منطقي (أقل من 18 سنة).")
        if n and r and annees_entre(n, r) < 18:
            raise ErreurPersonnel("تاريخ التوظيف غير منطقي: سن الموظف عند التوظيف أقل من 18 سنة.")
        for k, lib in DATES_CARRIERE[2:]:
            if r and k in d and d[k] < r:
                raise ErreurPersonnel(f"{lib} قبل تاريخ التوظيف.")
        if "date_affectation_direction" in d and "date_affectation" in d \
                and d["date_affectation"] < d["date_affectation_direction"]:
            raise ErreurPersonnel("تاريخ التعيين بالمؤسسة قبل تاريخ التعيين بالمديرية الإقليمية.")
        if self.cadre and self.cadre not in CADRES:
            raise ErreurPersonnel("الإطار: اختر من القائمة (" + "، ".join(CADRES) + ").")
        if self.grade and self.grade not in GRADES:
            raise ErreurPersonnel("الدرجة: اختر من القائمة (" + "، ".join(GRADES) + ").")
        if self.categorie == "directeur":
            self.cycle = ""  # قرار المدير: السلك والمسار المهني لا يخصان المدير
        if self.matiere and self.matiere not in MATIERES:
            raise ErreurPersonnel("مادة التدريس: اختر من القائمة (" + "، ".join(MATIERES) + ").")
        if self.exemption_fa not in ("", "agrege", "doctorat"):
            raise ErreurPersonnel("الاستثناء من الفائض غير صحيح.")
        if self.exemption_fa == "doctorat":
            if not self.date_exemption_fa:
                raise ErreurPersonnel("تاريخ الحصول على الدكتوراه إجباري للاستثناء من الفائض.")
            try:
                dd = date.fromisoformat(self.date_exemption_fa)
            except ValueError:
                raise ErreurPersonnel("تاريخ الحصول على الدكتوراه غير صحيح.") from None
            if dd > date.today():
                raise ErreurPersonnel("تاريخ الحصول على الدكتوراه في المستقبل.")
        elif self.date_exemption_fa:
            self.date_exemption_fa = ""
        if self.statut not in STATUTS:
            raise ErreurPersonnel("الوضعية غير صحيحة.")
        if self.statut != "actif" and not self.date_depart:
            raise ErreurPersonnel("تاريخ المغادرة إجباري للموظف غير العامل.")
        if self.date_depart and self.date_affectation and self.date_depart < self.date_affectation:
            raise ErreurPersonnel("تاريخ المغادرة قبل تاريخ التعيين.")


# ---------- القراءة ----------

def _annee_id(conn) -> int:
    a = annee_srv.annee_courante(conn)
    return a["id"] if a else -1


def _ligne_vers(conn, r: sqlite3.Row) -> Personnel:
    p = Personnel()
    for f in fields(p):
        if f.name in r.keys():
            v = r[f.name]
            setattr(p, f.name, ("" if v is None else v) if f.type in ("str", str) else v)
    p.dossier_disponible = bool(r["dossier_disponible"])
    p.sans_inspection = bool(r["sans_inspection"])
    p.unite = r["unite"] or ""
    p.classes = [c[0] for c in conn.execute(
        "SELECT a.classe_id FROM affectation_classe a JOIN classe c ON c.id=a.classe_id "
        "WHERE a.personnel_id=? AND c.annee_id=? ORDER BY c.code", (p.id, _annee_id(conn)))]
    return p


_SELECT = ("SELECT p.*, u.nom_ar AS unite FROM personnel p "
           "LEFT JOIN unite_scolaire u ON u.id = p.unite_id")


def lire(conn: sqlite3.Connection, pid: int) -> Personnel:
    r = conn.execute(_SELECT + " WHERE p.id=?", (pid,)).fetchone()
    if r is None:
        raise ErreurPersonnel("الموظف غير موجود.")
    return _ligne_vers(conn, r)


_ORDRE_CAT = {c: i for i, c in enumerate(("directeur", "enseignant", "educatrice", "assistant", "gardien", "proprete", "autre"))}


def lister(conn: sqlite3.Connection, texte: str = "", categorie: str | None = None,
           actifs_seulement: bool = True) -> list[Personnel]:
    """بالاسم أو النسب (عربي/فرنسي، بأي ترتيب)، أو برقم التأجير أو البطاقة الوطنية."""
    lignes = conn.execute(_SELECT).fetchall()
    cible = normaliser(texte)
    res = []
    for r in lignes:
        if actifs_seulement and r["statut"] != "actif":
            continue
        if categorie and r["categorie"] != categorie:
            continue
        if cible:
            noms = [f"{r['nom_ar']}{r['prenom_ar']}", f"{r['prenom_ar']}{r['nom_ar']}",
                    f"{r['nom_fr'] or ''}{r['prenom_fr'] or ''}", f"{r['prenom_fr'] or ''}{r['nom_fr'] or ''}",
                    r["ppr"] or "", r["cin"] or ""]
            if not any(cible in normaliser(n) for n in noms if n):
                continue
        res.append(_ligne_vers(conn, r))
    res.sort(key=lambda p: (p.statut != "actif", _ORDRE_CAT[p.categorie], p.nom_ar, p.prenom_ar))
    return res


def suggestions(conn: sqlite3.Connection, champ: str) -> list[str]:
    if champ not in CHAMPS_SUGGERES:
        raise ValueError(champ)
    return [r[0] for r in conn.execute(
        f"SELECT {champ}, COUNT(*) n FROM personnel WHERE {champ} IS NOT NULL AND {champ} != '' "
        f"GROUP BY {champ} ORDER BY n DESC, {champ}")]


def classes_annee(conn: sqlite3.Connection, unite: str | None = None) -> list[sqlite3.Row]:
    """أقسام السنة الجارية مع عدد تلاميذها الحاضرين (مسجل أو وافد).
    unite: اسم الوحدة المدرسية؛ إن أُعطي لا تُرجع إلا أقسامها (قرار المدير 2026-11-28)."""
    filtre, params = "", [_annee_id(conn)]
    if unite:
        filtre = " AND c.unite_id = (SELECT id FROM unite_scolaire WHERE nom_ar=?)"
        params.append(unite)
    return conn.execute(
        "SELECT c.id, c.code, (SELECT COUNT(*) FROM inscription i WHERE i.classe_id=c.id "
        "AND i.statut IN ('inscrit','arrive')) AS effectif, "
        "(SELECT GROUP_CONCAT(p.prenom_ar || ' ' || p.nom_ar, '، ') FROM affectation_classe a "
        " JOIN personnel p ON p.id=a.personnel_id WHERE a.classe_id=c.id AND p.statut='actif') AS enseignants "
        "FROM classe c WHERE c.annee_id=?" + filtre + " ORDER BY c.code", params).fetchall()


def enseignement(conn: sqlite3.Connection, p: Personnel) -> dict:
    """مستوى التدريس وعدد التلاميذ: من الأقسام المسندة إن وُجدت، وإلا من الإدخال اليدوي."""
    if p.classes:
        marques = ",".join("?" * len(p.classes))
        lignes = conn.execute(
            f"SELECT c.code, (SELECT COUNT(*) FROM inscription i WHERE i.classe_id=c.id "
            f"AND i.statut IN ('inscrit','arrive')) AS n FROM classe c WHERE c.id IN ({marques})",
            p.classes).fetchall()
        niveaux = []
        for r in lignes:
            for n in niveaux_du_code_classe(r["code"]):
                if n not in niveaux:
                    niveaux.append(n)
        # رمز القسم لا يتبع صيغة مسار (قسم أنشئ يدوياً مثلاً): مستويات تلاميذه المسجلين
        for (n,) in conn.execute(
                f"SELECT DISTINCT n.code FROM inscription i JOIN niveau n ON n.id=i.niveau_id "
                f"WHERE i.classe_id IN ({marques}) AND i.statut IN ('inscrit','arrive')", p.classes):
            if n in tx.NIVEAUX and n not in niveaux:
                niveaux.append(n)
        ordre = list(tx.NIVEAUX)
        niveaux.sort(key=ordre.index)
        niveau = "، ".join(tx.niveau_ar(n) for n in niveaux) or p.niveau_enseigne \
            or "، ".join(r["code"] for r in lignes)   # آخر حل: اسم القسم كما سمّاه المدير
        return {"niveau": niveau,
                "nb_eleves": sum(r["n"] for r in lignes),
                "classes": [r["code"] for r in lignes], "source": "أقسام"}
    return {"niveau": p.niveau_enseigne, "nb_eleves": p.nb_eleves, "classes": [], "source": "يدوي"}


# البيانات التي تطلبها وثائق الرخص ومحضر الاستئناف (حسب نماذج المدير)
_REQUIS_RH = (("ppr", "رقم التأجير"), ("cin", "رقم البطاقة الوطنية"), ("cadre", "الإطار"),
              ("grade", "الدرجة"), ("fonction", "المهمة"), ("adresse", "العنوان الشخصي"),
              ("telephone", "الهاتف"))
_REQUIS_ENSEIGNANT = (("cycle", "السلك"), ("matiere", "مادة التدريس"), ("heures_hebdo", "ساعات العمل"))


def manquants_documents(conn: sqlite3.Connection, p: Personnel) -> list[str]:
    """ما ينقص الملف لتوليد وثائق الرخص دون نقط فارغة."""
    requis = list(_REQUIS_RH)
    if p.categorie in ("enseignant", "educatrice"):
        requis += _REQUIS_ENSEIGNANT
    res = [lib for k, lib in requis if getattr(p, k) in ("", None)]
    if p.categorie in ("enseignant", "educatrice"):
        e = enseignement(conn, p)
        if not e["niveau"]:
            res.append("مستوى التدريس (أو إسناد قسم)")
        if e["nb_eleves"] in (None, ""):
            res.append("عدد التلاميذ (أو إسناد قسم)")
    return res


def manquants_tanzim(conn: sqlite3.Connection, p: Personnel) -> list[str]:
    """ما يلزم لوثيقة «التنظيم التربوي» (نموذج المدير). للأساتذة: مطلوب أيضاً عند حفظ الملف."""
    if p.categorie == "directeur":
        requis = [("ppr", "رقم التأجير"), ("date_recrutement", "تاريخ التوظيف"),
                  ("date_fonction", "تاريخ المهمة الحالية"), ("date_affectation", "تاريخ الالتحاق بالمؤسسة")]
    elif p.categorie == "assistant":
        requis = [("cin", "رقم البطاقة الوطنية"), ("date_affectation", "تاريخ الالتحاق بالمؤسسة")]
    elif p.categorie == "enseignant":
        requis = [("ppr", "رقم التأجير"), ("date_recrutement", "تاريخ التوظيف"),
                  ("date_affectation", "تاريخ الالتحاق بالمؤسسة")] + list(OBLIGATOIRES_ENSEIGNANT)
        requis.append(("matiere", "مادة التدريس"))
        if not p.sans_inspection:
            requis += list(OBLIGATOIRES_INSPECTION)
        if p.situation != "normal":
            requis += [("etab_charge", "المؤسسة الأصلية" if p.situation == "charge_in" else "مؤسسة التكليف"),
                       ("date_charge", "تاريخ التكليف")]
    else:
        return []
    res = [lib for k, lib in requis if getattr(p, k) in ("", None)]
    if p.categorie == "enseignant" and p.situation != "charge_out":
        e = enseignement(conn, p)
        if not e["classes"] and not p.niveau_enseigne:
            res.append("القسم المسند")
        if e["nb_eleves"] in (None, ""):
            res.append("عدد التلاميذ")
    return res


# قرار المدير (2026-11-03): هذه المعطيات مطلوبة عند ملء ملف الأستاذ(ة)
OBLIGATOIRES_ENSEIGNANT = (("grade", "الدرجة"), ("date_grade", "تاريخ الدرجة"), ("echelon", "الرتبة"),
                           ("date_echelon", "تاريخ الرتبة"))
OBLIGATOIRES_INSPECTION = (("note_inspection", "آخر نقطة تفتيش"), ("date_inspection", "تاريخ آخر تفتيش"),
                           ("inspecteur", "المفتش(ة) الذي منحها"))


def obligatoires_manquants(p: Personnel) -> list[str]:
    """ما يُشترط لحفظ ملف الأستاذ(ة) من الاستمارة: الدرجة والرتبة وتاريخهما وآخر تفتيش (أو «لم يُفتَّش بعد»)."""
    if p.categorie != "enseignant":
        return []
    requis = list(OBLIGATOIRES_ENSEIGNANT) + ([] if p.sans_inspection else list(OBLIGATOIRES_INSPECTION))
    return [lib for k, lib in requis if getattr(p, k) in ("", None)]


def manquants_carriere(p: Personnel) -> list[str]:
    """تواريخ المسار المهني اللازمة لتحديد الفائض (للأساتذة والمربين)."""
    if p.categorie not in ("enseignant", "educatrice"):
        return []
    return [lib for k, lib in DATES_CARRIERE if not getattr(p, k)]


def anciennetes(p: Personnel, le: date | None = None) -> dict[str, int | None]:
    """السن والأقدمية بالسنوات الكاملة في تاريخ معين (اليوم افتراضياً)."""
    le = le or date.today()

    def a(v):
        return annees_entre(date.fromisoformat(v), le) if v else None
    return {"age": a(p.date_naissance), "fonction": a(p.date_recrutement),
            "academie": a(p.date_affectation_academie), "direction": a(p.date_affectation_direction),
            "etablissement": a(p.date_affectation)}


def effectifs(conn: sqlite3.Connection) -> dict[str, int]:
    """البنية البشرية (محضر التسليم): عدد العاملين حسب الفئة."""
    d = {c: 0 for c in CATEGORIES}
    for r in conn.execute("SELECT categorie, COUNT(*) FROM personnel WHERE statut='actif' GROUP BY categorie"):
        d[r[0]] = r[1]
    return d


# ---------- الكتابة ----------

def _unite_id(conn, nom: str) -> int | None:
    if not nom:
        return None
    r = conn.execute("SELECT id FROM unite_scolaire WHERE nom_ar=?", (nom,)).fetchone()
    if r is None:
        raise ErreurPersonnel(f"الوحدة المدرسية «{nom}» غير موجودة في إعداد المؤسسة.")
    return r[0]


_COLONNES = ("nom_ar", "prenom_ar", "nom_fr", "prenom_fr", "sexe", "categorie", "ppr", "cin", "cadre",
             "grade", "fonction", "cycle", "matiere", "niveau_enseigne", "nb_eleves", "heures_hebdo",
             "adresse", "telephone", "date_affectation", "statut", "date_depart", "remarques",
             "date_naissance", "date_recrutement", "date_affectation_academie", "date_affectation_direction",
             "exemption_fa", "date_exemption_fa", "date_grade", "echelon", "date_echelon", "note_inspection",
             "date_inspection", "inspecteur", "date_fonction", "repos_matin", "repos_soir", "situation",
             "etab_charge", "date_charge", "matiere_tarl", "classes_tarl")


def enregistrer(conn: sqlite3.Connection, p: Personnel) -> int:
    """ينشئ الموظف أو يحدّثه، ويسند أقسامه في السنة الجارية."""
    p.valider()
    ancien = conn.execute("SELECT categorie FROM personnel WHERE id=?", (p.id,)).fetchone() if p.id else None
    if p.id and ancien is None:
        raise ErreurPersonnel("الموظف غير موجود.")
    if bool(ancien and ancien["categorie"] == "directeur") != (p.categorie == "directeur"):
        raise ErreurPersonnel("المدير يُعيَّن ويُغيَّر من صفحة «إعداد المؤسسة».")
    if ancien and ancien["categorie"] == "directeur" and p.statut != "actif":
        raise ErreurPersonnel("مغادرة المدير تُسجَّل بتعيين مدير جديد من صفحة «إعداد المؤسسة».")
    for k, lib in (("ppr", "رقم التأجير"), ("cin", "رقم البطاقة الوطنية")):
        v = getattr(p, k)
        if v and conn.execute(f"SELECT 1 FROM personnel WHERE {k}=? AND id IS NOT ?", (v, p.id)).fetchone():
            raise ErreurPersonnel(f"{lib} {v} مسجل لموظف آخر.")
    valeurs = [getattr(p, k) if getattr(p, k) not in ("",) else None for k in _COLONNES]
    valeurs[_COLONNES.index("statut")] = p.statut
    unite = _unite_id(conn, p.unite)
    annee = _annee_id(conn)
    if p.classes:
        valides = {r[0] for r in conn.execute("SELECT id FROM classe WHERE annee_id=?", (annee,))}
        if not set(p.classes) <= valides:
            raise ErreurPersonnel("قسم غير موجود في السنة الجارية.")
    with conn:
        if p.id is None:
            cols = ", ".join(_COLONNES)
            p.id = conn.execute(
                f"INSERT INTO personnel({cols}, unite_id, dossier_disponible, sans_inspection) VALUES "
                f"({', '.join('?' * len(_COLONNES))}, ?, ?, ?)",
                (*valeurs, unite, int(p.dossier_disponible), int(p.sans_inspection))).lastrowid
            action = "ajout"
        else:
            sets = ", ".join(f"{k}=?" for k in _COLONNES)
            conn.execute(f"UPDATE personnel SET {sets}, unite_id=?, dossier_disponible=?, sans_inspection=? "
                         f"WHERE id=?", (*valeurs, unite, int(p.dossier_disponible), int(p.sans_inspection), p.id))
            action = "modification"
        conn.execute("DELETE FROM affectation_classe WHERE personnel_id=? AND classe_id IN "
                     "(SELECT id FROM classe WHERE annee_id=?)", (p.id, annee))
        if p.statut == "actif":
            conn.executemany("INSERT INTO affectation_classe(personnel_id, classe_id) VALUES (?,?)",
                             [(p.id, c) for c in p.classes])
        conn.execute("INSERT INTO journal(action, cible, cible_id, details) VALUES (?, 'personnel', ?, ?)",
                     (action, p.id, f"{p.prenom_ar} {p.nom_ar}"))
    return p.id


def depart(conn: sqlite3.Connection, pid: int, statut: str, le: str, remarque: str = "") -> None:
    """تقاعد أو انتقال: الملف يبقى (لا حذف)، وتُرفع أقسام السنة الجارية."""
    p = lire(conn, pid)
    if statut == "actif":
        raise ErreurPersonnel("اختر وضعية المغادرة.")
    p.statut, p.date_depart = statut, le
    if remarque:
        p.remarques = f"{p.remarques}\n{remarque}".strip()
    p.classes = []
    enregistrer(conn, p)


def reintegrer(conn: sqlite3.Connection, pid: int) -> None:
    p = lire(conn, pid)
    p.statut, p.date_depart = "actif", ""
    enregistrer(conn, p)


# ما يمنع الحذف: سجلات تاريخية مرتبطة بالموظف (تبقى، والموظف يُسجَّل كمغادر بدل حذفه)
_LIENS = (("conge", "personnel_id", "رخص"), ("reprise_travail", "personnel_id", "محاضر استئناف"),
          ("document_genere", "personnel_id", "وثائق مولَّدة"),
          ("affectation_equipement", "personnel_id", "تجهيزات مسلَّمة"),
          ("conseil_membre", "personnel_id", "عضوية مجالس"), ("club", "animateur_id", "تأطير أندية"),
          ("examen_affectation", "personnel_id", "مهام في الامتحان"),
          ("pv_prise_service", "personnel_id", "محاضر التحاق"))


def liens(conn: sqlite3.Connection, pid: int) -> list[str]:
    res = []
    for t, col, lib in _LIENS:
        n = conn.execute(f"SELECT COUNT(*) FROM {t} WHERE {col}=?", (pid,)).fetchone()[0]
        if n:
            res.append(f"{lib} ({n})")
    return res


def supprimer(conn: sqlite3.Connection, pid: int) -> None:
    """حذف موظف أُدخل خطأً (طلب المدير 2026-11-03). يُرفض إن ارتبطت به سجلات، فتُسجَّل مغادرته بدل ذلك."""
    p = lire(conn, pid)
    if p.categorie == "directeur" or conn.execute(
            "SELECT 1 FROM mandat_directeur WHERE personnel_id=?", (pid,)).fetchone():
        raise ErreurPersonnel("المدير لا يُحذف؛ يُغيَّر من صفحة «إعداد المؤسسة».")
    l = liens(conn, pid)
    if l:
        raise ErreurPersonnel("لا يمكن حذف هذا الموظف لأن له سجلات في التطبيق: " + "، ".join(l) +
                              ". استعمل «مغادرة (انتقال، تقاعد...)» ليبقى التاريخ محفوظاً.")
    with conn:
        conn.execute("DELETE FROM affectation_classe WHERE personnel_id=?", (pid,))
        conn.execute("DELETE FROM personnel WHERE id=?", (pid,))
        conn.execute("INSERT INTO journal(action, cible, cible_id, details) VALUES ('suppression', 'personnel', ?, ?)",
                     (pid, f"{p.prenom_ar} {p.nom_ar}"))
