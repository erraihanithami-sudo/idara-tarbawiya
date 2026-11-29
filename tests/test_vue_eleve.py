"""الصفحة الجامعة للتلميذ (توجيه المدير 2026-11-29). بيانات وهمية."""

from idara.services import comportement as cp
from idara.services import vue_eleve as ve
from tests.test_eleves import _id, base  # noqa: F401  (fixture)


def test_vue_ensemble(base, dossier):  # noqa: F811
    a = _id(base, "X000000003")
    v = ve.vue_ensemble(base, a)
    assert v["nom"] and v["initiales"] and v["convocations"] == [] and v["observations"] == []
    assert any("هاتف" in t for t, _ in v["alertes"])
    for j in range(3):
        cp.enregistrer(base, cp.Observation(a, f"2026-10-0{j + 1}", "تأخر متكرر"))
    o = cp.observations(base, a)[0]["id"]
    cp.convoquer(base, dossier, o, "2026-10-05")
    v = ve.vue_ensemble(base, a)
    assert len(v["observations"]) == 3 and len(v["convocations"]) == 1
    assert v["convocations"][0]["motif"] == "تأخر متكرر"
    assert all(d["id"] != v["convocations"][0]["id"] for d in v["documents"])
    assert any("3 ملاحظات" in t and n == "important" for t, n in v["alertes"])
    # الأستاذ المسند للقسم
    cid = base.execute("SELECT classe_id FROM inscription WHERE eleve_id=?", (a,)).fetchone()[0]
    pid = base.execute("INSERT INTO personnel(nom_ar, prenom_ar, sexe, categorie, matiere) "
                       "VALUES ('الأستاذ', 'كريم', 'M', 'enseignant', 'اللغة العربية')").lastrowid
    base.execute("INSERT INTO affectation_classe(personnel_id, classe_id) VALUES (?,?)", (pid, cid))
    assert [e["nom"] for e in ve.enseignants(base, a)] == ["كريم الأستاذ"]
    base.execute("INSERT INTO tuteur(eleve_id, role, telephone) VALUES (?, 'tuteur', '0600000000')", (a,))
    assert ve.telephone_tuteur(base, a) == "0600000000"
    assert not any("هاتف" in t for t, _ in ve.alertes(base, a))
    assert ve.initiales("المثال", "يوسف") == "يا"
