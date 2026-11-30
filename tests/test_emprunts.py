"""سجل إعارة الوسائل التعليمية والتجهيزات (طلب المدير 2026-11-30). بيانات وهمية."""

from datetime import date, timedelta

import pytest

from idara.services import emprunts as em
from idara.services import inventaire as inv
from tests.test_eleves import base  # noqa: F401  (fixture)


def test_cycle_emprunt(base, dossier):  # noqa: F811
    hier = (date.today() - timedelta(days=3)).isoformat()
    aid = inv.enregistrer(base, inv.Article(designation="مجسم الكرة الأرضية", date_inscription=hier,
                                            type="وسائل تعليمية"))
    assert ("مجسم الكرة الأرضية", aid) in em.materiels_proposes(base)
    pid = base.execute("INSERT INTO personnel(nom_ar, prenom_ar, sexe, categorie) "
                       "VALUES ('التجريبي', 'سعيد', 'M', 'enseignant')").lastrowid
    assert ("سعيد التجريبي", pid) in em.emprunteurs_proposes(base)
    eid = em.enregistrer(base, em.Emprunt(materiel=" مجسم  الكرة الأرضية ", emprunteur="سعيد التجريبي",
                                          date_emprunt=hier, inventaire_id=aid, personnel_id=pid))
    e = em.lire(base, eid)
    assert e.materiel == "مجسم الكرة الأرضية" and e.en_cours and e.jours() == 3
    assert em.resume(base) == {"en_cours": 1, "rendus": 0, "degrades": 0, "emprunteurs": 1}
    with pytest.raises(em.ErreurEmprunt):
        em.retourner(base, eid, (date.today() - timedelta(days=5)).isoformat(), "جيدة")   # قبل الاستعارة
    with pytest.raises(em.ErreurEmprunt):
        em.retourner(base, eid, date.today().isoformat(), "")
    em.retourner(base, eid, date.today().isoformat(), "تحتاج صيانة", "انكسر الحامل")
    e = em.lire(base, eid)
    assert not e.en_cours and e.degrade and e.remarques == "انكسر الحامل"
    assert em.resume(base) == {"en_cours": 0, "rendus": 1, "degrades": 1, "emprunteurs": 0}
    with pytest.raises(em.ErreurEmprunt):
        em.retourner(base, eid, date.today().isoformat(), "جيدة")
    assert [x.id for x in em.lister(base, "rendus")] == [eid] and em.lister(base, "en_cours") == []
    assert [x.id for x in em.lister(base, texte="الكرة")] == [eid]
    for mauvais in (em.Emprunt("", "س", hier), em.Emprunt("و", "", hier), em.Emprunt("و", "س", ""),
                    em.Emprunt("و", "س", (date.today() + timedelta(days=1)).isoformat()),
                    em.Emprunt("و", "س", hier, etat_emprunt="؟"), em.Emprunt("و", "س", hier, quantite=0)):
        with pytest.raises(em.ErreurEmprunt):
            em.enregistrer(base, mauvais)
    chemin = em.generer_registre(base, dossier)
    from docx import Document
    texte = "\n".join(c.text for t in Document(chemin).tables for r in t.rows for c in r.cells)
    assert "مجسم الكرة الأرضية" in texte and "توقيع المستعير(ة)" in texte
    with pytest.raises(em.ErreurEmprunt):
        em.generer_registre(base, dossier, "en_cours")
    em.supprimer(base, eid)
    assert em.lister(base) == []
