"""الصفحة الجامعة للتلميذ (توجيه المدير 2026-11-29، على نموذج الصورة المرسلة): رأس بالهوية، والأساتذة المسندون
للقسم، والتنبيهات، والوثائق المسلمة، وأرشيف استدعاءات الولي، والملاحظات السلوكية، ثم إجراءات سريعة.
تُجمع هنا المعطيات من خدمات البرنامج القائمة دون محتوى جديد."""

from __future__ import annotations

import sqlite3

from idara.services import annee as annee_srv
from idara.services import eleves as el
from idara.services import textes as tx

CODE_CONVOCATION = "convocation_parent"


def initiales(nom: str, prenom: str) -> str:
    """حرفان للصورة الرمزية: أول حرف من الاسم ثم من النسب."""
    def premiere(x: str) -> str:
        x = x.strip()
        if x.startswith("ال") and len(x) > 3:   # «المثال» ← م لا ا
            x = x[2:]
        return x[:1]
    return "".join(premiere(x) for x in (prenom or "", nom or "") if x and x.strip()) or "؟"


def enseignants(conn: sqlite3.Connection, eleve_id: int) -> list[dict]:
    """الأساتذة المسندون لقسم التلميذ في السنة الجارية (من بطاقات الموظفين)."""
    a = annee_srv.annee_courante(conn)
    if a is None:
        return []
    return [dict(r) for r in conn.execute(
        "SELECT p.id, p.prenom_ar || ' ' || p.nom_ar AS nom, p.sexe, p.matiere "
        "FROM inscription i JOIN affectation_classe ac ON ac.classe_id=i.classe_id "
        "JOIN personnel p ON p.id=ac.personnel_id WHERE i.eleve_id=? AND i.annee_id=? "
        "ORDER BY p.nom_ar, p.prenom_ar", (eleve_id, a["id"]))]


def convocations(conn: sqlite3.Connection, eleve_id: int) -> list[dict]:
    """استدعاءات الولي المولدة لهذا التلميذ، مع سببها إن صدرت عن ملاحظة سلوكية."""
    return [dict(r) for r in conn.execute(
        "SELECT d.id, d.date_generation, d.fichier_archive, o.nature AS motif, o.date_obs "
        "FROM document_genere d JOIN modele_document m ON m.id=d.modele_id "
        "LEFT JOIN observation_comportement o ON o.convocation_document_id=d.id "
        "WHERE d.eleve_id=? AND m.code=? ORDER BY d.id DESC", (eleve_id, CODE_CONVOCATION))]


def observations(conn: sqlite3.Connection, eleve_id: int) -> list[dict]:
    """الملاحظات السلوكية للسنة الجارية."""
    a = annee_srv.annee_courante(conn)
    if a is None:
        return []
    return [dict(r) for r in conn.execute(
        "SELECT id, date_obs, nature, description, mesure, convocation_document_id FROM observation_comportement "
        "WHERE eleve_id=? AND annee_id=? ORDER BY date_obs DESC, id DESC", (eleve_id, a["id"]))]


def telephone_tuteur(conn: sqlite3.Connection, eleve_id: int) -> str:
    for role in ("tuteur", "pere", "mere"):
        r = conn.execute("SELECT telephone FROM tuteur WHERE eleve_id=? AND role=?", (eleve_id, role)).fetchone()
        if r and r[0]:
            return r[0]
    return ""


def alertes(conn: sqlite3.Connection, eleve_id: int, obs: list[dict] | None = None) -> list[tuple[str, str]]:
    """تنبيهات آلية: (النص، الدرجة: important أو info). لا تنبيه = لائحة فارغة."""
    r = el.fiche(conn, eleve_id)
    res: list[tuple[str, str]] = []
    if r["inscription_id"] is None:
        res.append(("التلميذ(ة) غير مسجل(ة) في السنة الجارية.", "important"))
    elif r["statut"] in el.SORTIES:
        res.append((f"الوضعية: {el.STATUTS[r['statut']]}.", "important"))
    if r["inscription_id"] is not None and r["niveau"] and not r["niveau_confirme"]:
        res.append(("المستوى مقترح ولم يُؤكَّد بعد: أكّده في «استيراد مسار» قبل توليد الشهادات.", "important"))
    if r["inscription_id"] is not None and not r["classe"]:
        res.append(("لا قسم مسند للتلميذ(ة) في السنة الجارية.", "important"))
    if not r["date_naissance"]:
        res.append(("تاريخ الازدياد غير مسجل.", "info"))
    if not telephone_tuteur(conn, eleve_id):
        res.append(("لا رقم هاتف لولي الأمر: أضفه في «أولياء الأمور».", "info"))
    obs = observations(conn, eleve_id) if obs is None else obs
    if len(obs) >= 3:
        res.append((f"{len(obs)} ملاحظات سلوكية هذه السنة: تستحق المتابعة.", "important"))
    from idara.services import inzar   # الإنذار المبكر للهدر (طلب المدير 2026-12-01)
    x = inzar.signaux_eleve(conn, eleve_id)
    if x is not None and x.niveau != "suivi":
        res.append((f"الإنذار المبكر: {inzar.NIVEAUX_RISQUE[x.niveau]} للانقطاع ("
                    + "؛ ".join(s.texte for s in x.signaux) + ").", "important"))
    return res


def vue_ensemble(conn: sqlite3.Connection, eleve_id: int) -> dict:
    r = el.fiche(conn, eleve_id)
    obs = observations(conn, eleve_id)
    docs = [dict(d) for d in el.documents(conn, eleve_id)]
    conv = convocations(conn, eleve_id)
    ids_conv = {c["id"] for c in conv}
    niveau = tx.niveau_ar(r["niveau"]) if r["niveau"] in tx.NIVEAUX else ""
    return {
        "eleve": dict(r), "initiales": initiales(r["nom_ar"], r["prenom_ar"]),
        "nom": el.nom_complet(r), "niveau": niveau, "classe": r["classe"] or "",
        "statut": el.STATUTS.get(r["statut"], "غير مسجل في السنة الجارية"),
        "enseignants": enseignants(conn, eleve_id), "alertes": alertes(conn, eleve_id, obs),
        "observations": obs, "convocations": conv,
        "documents": [d for d in docs if d["id"] not in ids_conv],
        "telephone": telephone_tuteur(conn, eleve_id),
    }
