"""تتبع حمل الأستاذات (طلب المدير 2026-12-01، فكرة مأخوذة من Le Gestionnaire 1.9.8 ومبرمجة بطريقتنا).

يُدخل المدير تاريخ الولادة المرتقب فقط، فيهيئ رخصة الولادة وتعويض القسم قبل وقتها:
- في بطاقة الموظفة: تنبيه بالتاريخ المرتقب وعدد الأيام المتبقية.
- في «ماذا أفعل اليوم؟»: ولادة مرتقبة خلال 30 يوماً.
- يُغلق التتبع تلقائياً حين تُسجَّل للموظفة رخصة ولادة تبدأ بعد تاريخ الإدخال، أو يدوياً.
معطى صحي حساس: لا يظهر في أي وثيقة مطبوعة، ولا في شاشة العرض.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta

from idara.data.journal import journaliser
from idara.services import textes as tx

DELAI_ALERTE = 30


class ErreurGrossesse(ValueError):
    pass


@dataclass
class Suivi:
    id: int
    personnel_id: int
    nom: str
    date_prevue: str
    remarques: str

    def jours(self, le: date | None = None) -> int:
        return (date.fromisoformat(self.date_prevue) - (le or date.today())).days


def _fermer_si_conge(conn: sqlite3.Connection) -> None:
    conn.execute(
        "UPDATE suivi_grossesse SET cloture=1 WHERE cloture=0 AND EXISTS (SELECT 1 FROM conge c "
        "JOIN type_conge t ON t.id=c.type_conge_id WHERE c.personnel_id=suivi_grossesse.personnel_id "
        "AND t.libelle_ar LIKE '%الولادة%' AND c.date_debut >= date(suivi_grossesse.cree_le))")


def enregistrer(conn: sqlite3.Connection, personnel_id: int, date_prevue: str, remarques: str = "") -> int:
    r = conn.execute("SELECT sexe FROM personnel WHERE id=?", (personnel_id,)).fetchone()
    if r is None:
        raise ErreurGrossesse("الموظف(ة) غير موجود(ة).")
    if r[0] != "F":
        raise ErreurGrossesse("التتبع خاص بالموظفات.")
    try:
        d = date.fromisoformat(date_prevue)
    except (TypeError, ValueError):
        raise ErreurGrossesse("تاريخ الولادة المرتقب غير صحيح.") from None
    if d < date.today() - timedelta(days=30) or d > date.today() + timedelta(days=300):
        raise ErreurGrossesse("تاريخ الولادة المرتقب خارج المدة المعقولة (أقل من عشرة أشهر من اليوم).")
    with conn:
        ex = conn.execute("SELECT id FROM suivi_grossesse WHERE personnel_id=? AND cloture=0",
                          (personnel_id,)).fetchone()
        if ex:
            conn.execute("UPDATE suivi_grossesse SET date_prevue=?, remarques=? WHERE id=?",
                         (d.isoformat(), remarques.strip(), ex[0]))
            sid = ex[0]
        else:
            sid = conn.execute("INSERT INTO suivi_grossesse(personnel_id, date_prevue, remarques) VALUES (?,?,?)",
                               (personnel_id, d.isoformat(), remarques.strip())).lastrowid
    journaliser(conn, "modification", "suivi_grossesse", sid)
    return sid


def cloturer(conn: sqlite3.Connection, personnel_id: int) -> None:
    with conn:
        conn.execute("UPDATE suivi_grossesse SET cloture=1 WHERE personnel_id=? AND cloture=0", (personnel_id,))


def _ligne(r) -> Suivi:
    return Suivi(r["id"], r["personnel_id"], f"{r['prenom_ar']} {r['nom_ar']}", r["date_prevue"], r["remarques"] or "")


def en_cours(conn: sqlite3.Connection, personnel_id: int | None = None) -> list[Suivi]:
    with conn:
        _fermer_si_conge(conn)
    sql = ("SELECT g.*, p.nom_ar, p.prenom_ar FROM suivi_grossesse g JOIN personnel p ON p.id=g.personnel_id "
           "WHERE g.cloture=0 AND p.statut='actif'")
    args: tuple = ()
    if personnel_id is not None:
        sql += " AND g.personnel_id=?"
        args = (personnel_id,)
    return [_ligne(r) for r in conn.execute(sql + " ORDER BY g.date_prevue", args)]


def suivi(conn: sqlite3.Connection, personnel_id: int) -> Suivi | None:
    ls = en_cours(conn, personnel_id)
    return ls[0] if ls else None


def texte_alerte(s: Suivi, le: date | None = None) -> str:
    j = s.jours(le)
    quand = (f"بعد {j} يوماً" if j > 2 else "بعد يومين" if j == 2 else "غداً" if j == 1 else "اليوم" if j == 0
             else f"منذ {-j} يوماً")
    return (f"ولادة مرتقبة في {tx.date_chiffres(s.date_prevue)} ({quand}): هيئ رخصة الولادة وتعويض "
            "القسم.")


def proches(conn: sqlite3.Connection, le: date | None = None, delai: int = DELAI_ALERTE) -> list[Suivi]:
    le = le or date.today()
    return [s for s in en_cours(conn) if s.jours(le) <= delai]
