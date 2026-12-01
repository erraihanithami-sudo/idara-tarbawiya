"""الصفحة الجامعة للموظف (توجيه المدير 2026-11-29: مظهر بطاقة التلميذ مطبَّقاً على بطاقة الأستاذ): الهوية،
والأقسام المسندة، والتنبيهات، والرخص، والوثائق المولدة، ثم إجراءات سريعة. المعطيات من خدمات البرنامج القائمة."""

from __future__ import annotations

import sqlite3

from idara.services import conges as cg
from idara.services import personnel as rh
from idara.services import textes as tx
from idara.services.vue_eleve import initiales

STATUTS = rh.STATUTS


def documents(conn: sqlite3.Connection, pid: int) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT d.id, d.date_generation, d.fichier_archive, m.titre FROM document_genere d "
        "JOIN modele_document m ON m.id=d.modele_id WHERE d.personnel_id=? ORDER BY d.id DESC", (pid,))]


def alertes(conn: sqlite3.Connection, p: rh.Personnel) -> list[tuple[str, str]]:
    res: list[tuple[str, str]] = []
    if p.statut != "actif":
        res.append((f"الوضعية: {STATUTS.get(p.statut, p.statut)}"
                    + (f" منذ {tx.date_chiffres(p.date_depart)}" if p.date_depart else "") + ".", "important"))
    m = rh.obligatoires_manquants(p)
    if m:
        res.append(("معطيات التنظيم التربوي الناقصة: " + "، ".join(m) + ".", "important"))
    m = rh.manquants_documents(conn, p)
    if m:
        res.append(("ينقص لتوليد وثائق الرخص: " + "، ".join(m) + ".", "important"))
    m = rh.manquants_carriere(p)
    if m:
        res.append(("تواريخ المسار المهني (لتحديد الفائض): " + "، ".join(m) + ".", "info"))
    if p.sexe == "F" and p.id:   # تتبع الحمل (طلب المدير 2026-12-01): للمدير فقط، لا يُطبع
        from idara.services import grossesse as gr
        g = gr.suivi(conn, p.id)
        if g is not None:
            res.append((gr.texte_alerte(g), "important" if g.jours() <= gr.DELAI_ALERTE else "info"))
    if not p.dossier_disponible:
        res.append(("الملف الإداري للموظف غير مؤشَّر عليه كمتوفر بالمؤسسة.", "info"))
    return res


def vue_ensemble(conn: sqlite3.Connection, pid: int) -> dict:
    p = rh.lire(conn, pid)
    ens = rh.enseignement(conn, p) if p.categorie in ("enseignant", "educatrice") else None
    return {
        "personnel": p, "nom": f"{p.prenom_ar} {p.nom_ar}", "initiales": initiales(p.nom_ar, p.prenom_ar),
        "categorie": rh.libelle_categorie(p.categorie, p.sexe), "statut": STATUTS.get(p.statut, p.statut),
        "enseignement": ens, "alertes": alertes(conn, p),
        "conges": [dict(r) for r in cg.lister(conn, pid)], "documents": documents(conn, pid),
        "anciennetes": rh.anciennetes(p), "grossesse": _grossesse(conn, p),
    }


def _grossesse(conn, p):
    if p.sexe != "F":
        return None
    from idara.services import grossesse as gr
    return gr.suivi(conn, p.id)
