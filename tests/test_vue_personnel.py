"""الصفحة الجامعة للموظف (توجيه المدير 2026-11-29). بيانات وهمية."""

from idara.services import personnel as rh
from idara.services import vue_personnel as vp
from tests.test_eleves import base  # noqa: F401  (fixture)


def test_vue_personnel(base):  # noqa: F811
    pid = rh.enregistrer(base, rh.Personnel(nom_ar="التجريبي", prenom_ar="سعاد", sexe="F", categorie="educatrice",
                                            ppr="900111"))
    v = vp.vue_ensemble(base, pid)
    assert v["nom"] == "سعاد التجريبي" and v["initiales"] == "ست" and v["conges"] == [] and v["documents"] == []
    assert v["enseignement"] is not None and v["statut"] == rh.STATUTS["actif"]
    assert any("ينقص لتوليد وثائق الرخص" in t for t, _ in v["alertes"])
    rh.depart(base, pid, "mute", "2026-11-01")
    assert any("منتقل" in t and "01/11/2026" in t for t, _ in vp.vue_ensemble(base, pid)["alertes"])
