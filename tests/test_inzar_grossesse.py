"""الإنذار المبكر للهدر وتتبع حمل الأستاذات (طلب المدير 2026-12-01). بيانات وهمية."""

from datetime import date, timedelta

import pytest

from idara.services import aujourdhui as aj
from idara.services import comportement as cp
from idara.services import grossesse as gr
from idara.services import inzar
from idara.services import personnel as rh
from idara.services import vue_eleve as ve
from idara.services import vue_personnel as vp
from tests.test_eleves import _confirmer, _id, base  # noqa: F401  (fixture)


def test_inzar(base, dossier):  # noqa: F811
    assert [x.nom for x in inzar.analyser(base)] == ["آدم الاختبار"]   # 16 سنة في مستوى مقترح
    with pytest.raises(inzar.ErreurInzar):
        inzar.generer_liste(base, dossier)
    # التأخر الدراسي حسب السن: مولود 2010 في المستوى الرابع (السن النظامي 9)
    adam = _id(base, "X000000005")
    _confirmer(base, "X000000005", "4AP")
    x = inzar.signaux_eleve(base, adam)
    assert x is not None and [s.cle for s in x.signaux] == ["retard"] and x.niveau == "suivi"
    assert "16 سنة، والسن النظامي لمستواه 9 سنوات" in x.signaux[0].texte
    # الغياب (نقطتان) والسلوك: خطر مرتفع
    yo = _id(base, "X000000003")
    with pytest.raises(inzar.ErreurInzar):
        inzar.enregistrer_absence(base, yo, "2026-10", "أربعون")
    with pytest.raises(inzar.ErreurInzar):
        inzar.enregistrer_absence(base, yo, "2026-10", 40)
    inzar.enregistrer_absence(base, yo, "2026-10", "6")
    inzar.enregistrer_absence(base, yo, "2026-11", "2,5")
    assert inzar.absences(base, yo) == [("2026-10", 6.0), ("2026-11", 2.5)]
    for j in range(2):
        cp.enregistrer(base, cp.Observation(yo, f"2026-10-0{j + 1}", "تأخر متكرر"))
    x = inzar.signaux_eleve(base, yo)
    assert {s.cle for s in x.signaux} == {"absence", "comportement"} and x.score == 3 and x.niveau == "eleve"
    assert "8.5" in x.signaux[0].texte and "أكتوبر" in x.signaux[0].texte
    assert inzar.analyser(base)[0].eleve_id == yo
    assert inzar.resume(base) == {"eleve": 1, "moyen": 0, "suivi": 1, "absences": 1}
    assert any("الإنذار المبكر: خطر مرتفع" in t for t, _ in ve.alertes(base, yo))
    assert any("خطر مرتفع للانقطاع" in t["texte"] for t in aj.taches(base))
    chemin = inzar.generer_liste(base, dossier)
    assert chemin.exists() and "المهددون" in chemin.name
    # صفر يحذف السطر
    inzar.enregistrer_absence(base, yo, "2026-10", 0)
    assert inzar.absences(base, yo) == [("2026-11", 2.5)]


def test_grossesse(base):  # noqa: F811
    pid = rh.enregistrer(base, rh.Personnel(nom_ar="التجريبية", prenom_ar="نادية", sexe="F", categorie="enseignant"))
    hid = rh.enregistrer(base, rh.Personnel(nom_ar="التجريبي", prenom_ar="سمير", sexe="M", categorie="enseignant"))
    with pytest.raises(gr.ErreurGrossesse):
        gr.enregistrer(base, hid, (date.today() + timedelta(days=20)).isoformat())
    with pytest.raises(gr.ErreurGrossesse):
        gr.enregistrer(base, pid, (date.today() + timedelta(days=400)).isoformat())
    assert gr.suivi(base, pid) is None and vp.vue_ensemble(base, pid)["grossesse"] is None
    gr.enregistrer(base, pid, (date.today() + timedelta(days=60)).isoformat())
    gr.enregistrer(base, pid, (date.today() + timedelta(days=20)).isoformat(), "ملاحظة")   # تعديل لا تكرار
    assert len(gr.en_cours(base)) == 1 and gr.suivi(base, pid).remarques == "ملاحظة"
    assert any("ولادة مرتقبة" in t and "بعد 20 يوماً" in t for t, _ in vp.alertes(base, rh.lire(base, pid)))
    assert any("نادية التجريبية" in t["texte"] for t in aj.taches(base))
    # رخصة ولادة تُغلق التتبع
    tid = base.execute("SELECT id FROM type_conge WHERE libelle_ar='رخصة الولادة'").fetchone()[0]
    base.execute("INSERT INTO conge(personnel_id, type_conge_id, date_debut, duree_jours, date_fin) "
                 "VALUES (?,?,?,98,?)", (pid, tid, date.today().isoformat(),
                                         (date.today() + timedelta(days=97)).isoformat()))
    assert gr.suivi(base, pid) is None
    gr.enregistrer(base, pid, (date.today() + timedelta(days=200)).isoformat())
    gr.cloturer(base, pid)
    assert gr.en_cours(base) == []
