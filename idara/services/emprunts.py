"""سجل إعارة الوسائل التعليمية والتجهيزات (طلب المدير 2026-11-30).

لكل استعارة: الوسيلة (من سجل الجرد أو بالكتابة)، والعدد، والأستاذ(ة) المستعير(ة)، وتاريخ الاستعارة والحالة عندها،
ثم تاريخ الإرجاع والحالة عنده. ما لا تاريخ إرجاع له معار حالياً.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from idara.data.dossier import DossierDonnees
from idara.data.journal import journaliser
from idara.services import textes as tx

ETATS = ("جيدة", "مقبولة", "تحتاج صيانة", "معطلة")


class ErreurEmprunt(ValueError):
    """رسالة موجهة للمدير بالعربية."""


@dataclass
class Emprunt:
    materiel: str
    emprunteur: str
    date_emprunt: str
    etat_emprunt: str = "جيدة"
    quantite: int = 1
    personnel_id: int | None = None
    inventaire_id: int | None = None
    date_retour: str = ""
    etat_retour: str = ""
    remarques: str = ""
    id: int | None = None

    @property
    def en_cours(self) -> bool:
        return not self.date_retour

    @property
    def degrade(self) -> bool:
        """أُرجعت الوسيلة بحالة أسوأ مما كانت عليه عند الاستعارة."""
        return bool(self.etat_retour) and _rang(self.etat_retour) > _rang(self.etat_emprunt)

    def jours(self, au: date | None = None) -> int:
        fin = date.fromisoformat(self.date_retour) if self.date_retour else (au or date.today())
        return (fin - date.fromisoformat(self.date_emprunt)).days


def _rang(etat: str) -> int:
    return ETATS.index(etat) if etat in ETATS else 0


def _date(v: str, nom: str, obligatoire: bool = False) -> str:
    v = (v or "").strip()
    if not v:
        if obligatoire:
            raise ErreurEmprunt(f"{nom}: إجباري.")
        return ""
    try:
        d = date.fromisoformat(v)
    except ValueError:
        raise ErreurEmprunt(f"{nom}: تاريخ غير صحيح.") from None
    if d > date.today():
        raise ErreurEmprunt(f"{nom}: تاريخ في المستقبل.")
    return v


def _valider(e: Emprunt) -> Emprunt:
    e.materiel = " ".join((e.materiel or "").split())
    e.emprunteur = " ".join((e.emprunteur or "").split())
    if not e.materiel:
        raise ErreurEmprunt("الوسيلة أو التجهيز: إجباري.")
    if not e.emprunteur:
        raise ErreurEmprunt("الأستاذ(ة) المستعير(ة): إجباري.")
    if int(e.quantite or 0) < 1:
        raise ErreurEmprunt("العدد: واحد على الأقل.")
    e.date_emprunt = _date(e.date_emprunt, "تاريخ الاستعارة", True)
    if e.etat_emprunt not in ETATS:
        raise ErreurEmprunt("الحالة عند الاستعارة: اختر من اللائحة.")
    e.date_retour = _date(e.date_retour, "تاريخ الإرجاع")
    if e.date_retour:
        if e.date_retour < e.date_emprunt:
            raise ErreurEmprunt("تاريخ الإرجاع قبل تاريخ الاستعارة.")
        if e.etat_retour not in ETATS:
            raise ErreurEmprunt("الحالة عند الإرجاع: اختر من اللائحة.")
    else:
        e.etat_retour = ""
    e.remarques = " ".join((e.remarques or "").split())
    return e


_CHAMPS = ("materiel", "inventaire_id", "quantite", "personnel_id", "emprunteur", "date_emprunt", "etat_emprunt",
           "date_retour", "etat_retour", "remarques")


def enregistrer(conn: sqlite3.Connection, e: Emprunt) -> int:
    e = _valider(e)
    vals = [getattr(e, k) or None for k in _CHAMPS]
    vals[2] = int(e.quantite)
    with conn:
        if e.id is None:
            e.id = conn.execute(f"INSERT INTO emprunt_materiel({', '.join(_CHAMPS)}) "
                                f"VALUES ({', '.join('?' * len(_CHAMPS))})", vals).lastrowid
        else:
            conn.execute(f"UPDATE emprunt_materiel SET {', '.join(k + '=?' for k in _CHAMPS)} WHERE id=?",
                         [*vals, e.id])
    journaliser(conn, "emprunt", "emprunt_materiel", e.id, f"{e.materiel} · {e.emprunteur}")
    return e.id


def lire(conn: sqlite3.Connection, eid: int) -> Emprunt:
    r = conn.execute("SELECT * FROM emprunt_materiel WHERE id=?", (eid,)).fetchone()
    if r is None:
        raise ErreurEmprunt("الاستعارة غير موجودة.")
    return _ligne(r)


def _ligne(r) -> Emprunt:
    return Emprunt(materiel=r["materiel"], emprunteur=r["emprunteur"], date_emprunt=r["date_emprunt"],
                   etat_emprunt=r["etat_emprunt"], quantite=r["quantite"], personnel_id=r["personnel_id"],
                   inventaire_id=r["inventaire_id"], date_retour=r["date_retour"] or "",
                   etat_retour=r["etat_retour"] or "", remarques=r["remarques"] or "", id=r["id"])


def retourner(conn: sqlite3.Connection, eid: int, date_retour: str, etat_retour: str, remarques: str = "") -> None:
    """تسجيل الإرجاع: التاريخ والحالة عنده."""
    e = lire(conn, eid)
    if not e.en_cours:
        raise ErreurEmprunt("سُجّل إرجاع هذه الوسيلة من قبل.")
    e.date_retour, e.etat_retour = date_retour, etat_retour
    if remarques and remarques.strip():
        e.remarques = " · ".join(x for x in (e.remarques, remarques.strip()) if x)
    if not e.date_retour:
        raise ErreurEmprunt("تاريخ الإرجاع: إجباري.")
    enregistrer(conn, e)


def supprimer(conn: sqlite3.Connection, eid: int) -> None:
    e = lire(conn, eid)
    with conn:
        conn.execute("DELETE FROM emprunt_materiel WHERE id=?", (eid,))
    journaliser(conn, "suppression", "emprunt_materiel", eid, f"{e.materiel} · {e.emprunteur}")


def lister(conn: sqlite3.Connection, etat: str = "tous", texte: str = "") -> list[Emprunt]:
    """etat: en_cours (المعارة حالياً)، rendus (المُرجعة)، أو tous."""
    sql = "SELECT * FROM emprunt_materiel WHERE 1=1"
    args: list = []
    if etat == "en_cours":
        sql += " AND date_retour IS NULL"
    elif etat == "rendus":
        sql += " AND date_retour IS NOT NULL"
    t = " ".join((texte or "").split())
    if t:
        sql += " AND (materiel LIKE ? OR emprunteur LIKE ? OR remarques LIKE ?)"
        args += [f"%{t}%"] * 3
    sql += " ORDER BY " + ("date_emprunt DESC, id DESC" if etat != "rendus" else "date_retour DESC, id DESC")
    return [_ligne(r) for r in conn.execute(sql, args)]


def resume(conn: sqlite3.Connection) -> dict:
    tous = lister(conn)
    cours = [e for e in tous if e.en_cours]
    return {"en_cours": len(cours), "rendus": len(tous) - len(cours),
            "degrades": sum(1 for e in tous if e.degrade),
            "emprunteurs": len({e.emprunteur for e in cours})}


def materiels_proposes(conn: sqlite3.Connection) -> list[tuple[str, int]]:
    """الوسائل المقترحة من سجل الجرد (غير الممحوة): الوسائل التعليمية أولاً."""
    return [(r[1], r[0]) for r in conn.execute(
        "SELECT id, designation FROM inventaire WHERE radie_le IS NULL "
        "ORDER BY type!='وسائل تعليمية', designation")]


def emprunteurs_proposes(conn: sqlite3.Connection) -> list[tuple[str, int]]:
    """الأساتذة والأطر الذين يزاولون عملهم."""
    return [(f"{r['prenom_ar']} {r['nom_ar']}", r["id"]) for r in conn.execute(
        "SELECT id, nom_ar, prenom_ar FROM personnel WHERE statut='actif' "
        "ORDER BY categorie!='enseignant', nom_ar, prenom_ar")]


def generer_registre(conn: sqlite3.Connection, dossier: DossierDonnees, etat: str = "tous") -> Path:
    """سجل الإعارة (Word، أفقي) بأعمدته، مع التوقيعين أمام كل سطر."""
    from docx.enum.section import WD_ORIENT
    from docx.shared import Cm

    from idara.services.docs_association import _cellule, _nouveau, _ombre, para, tableau
    from idara.services.soutien import _entete
    ls = list(reversed(lister(conn, etat)))
    if not ls:
        raise ErreurEmprunt("لا استعارات في السجل" + (" معارة حالياً" if etat == "en_cours" else "") + ".")
    d = _nouveau()
    s = d.sections[0]
    s.orientation = WD_ORIENT.LANDSCAPE
    s.page_width, s.page_height = s.page_height, s.page_width
    s.left_margin = s.right_margin = Cm(1.0)
    s.top_margin = s.bottom_margin = Cm(1.0)
    _entete(d, conn, dossier, "سجل إعارة الوسائل التعليمية والتجهيزات",
            {"en_cours": "الوسائل المعارة حالياً", "rendus": "الوسائل المُرجعة"}.get(etat, "كل الاستعارات")
            + f" · الوضعية في {date.today():%d/%m/%Y}")
    cols = ["ر.ت", "الوسيلة أو التجهيز", "العدد", "الأستاذ(ة)", "تاريخ الاستعارة", "الحالة عند الاستعارة",
            "توقيع المستعير(ة)", "تاريخ الإرجاع", "الحالة عند الإرجاع", "توقيع المسؤول(ة)", "ملاحظات"]
    larg = [1.0, 4.6, 1.2, 3.6, 2.1, 2.2, 2.3, 2.1, 2.2, 2.3, 3.1]
    t = tableau(d, 1 + len(ls), len(cols), largeurs=larg)
    for j, c in enumerate(cols):
        _cellule(t.cell(0, j), c, gras=True, taille=8.5)
        _ombre(t.cell(0, j), "E7E8F8")
    for i, e in enumerate(ls, start=1):
        vals = [str(i), e.materiel, str(e.quantite), e.emprunteur, tx.date_chiffres(e.date_emprunt), e.etat_emprunt,
                "", tx.date_chiffres(e.date_retour) if e.date_retour else "", e.etat_retour, "", e.remarques]
        for j, v in enumerate(vals):
            _cellule(t.cell(i, j), v, taille=8.5)
    para(d, "", apres=2)
    rep = dossier.archives / "إعارة الوسائل"
    rep.mkdir(parents=True, exist_ok=True)
    chemin = rep / f"{datetime.now():%Y%m%d_%H%M%S}_سجل_الإعارة.docx"
    n = 1
    while chemin.exists():
        n += 1
        chemin = chemin.with_name(f"{chemin.stem}_{n}.docx")
    d.save(chemin)
    return chemin
