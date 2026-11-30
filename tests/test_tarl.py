"""استيراد نتائج الرائزين من مسار. بيانات وهمية."""

from idara.services import tarl
from tests.test_eleves import base  # noqa: F401  (fixture)


def test_resultats_soutien(tmp_path, base):  # noqa: F811
    """تصدير «نتائج الاختبار الخاص بتلاميذ المؤسسة» (طلب المدير 2026-11-29): القبلي والبعدي، والغياب، وعمود «مسألة»."""
    from tests.fabrique_tarl import classeur_resultats_soutien
    pre = classeur_resultats_soutien(tmp_path / "pre.xlsx", [
        ("X000000001", "تلميذ أ", "1APG-2APG-3APG", "حرف", "débutant", "رقمان", False),
        ("X000000002", "تلميذ ب", "1APG-2APG-3APG", None, None, None, True)])
    post = classeur_resultats_soutien(tmp_path / "post.xlsx", [
        ("X000000001", "تلميذ أ", "1APG-2APG-3APG", "كلمة", "lettre", "جمع", False)], epreuve=" رائز الموضعة البعدي")
    f = tarl.lire_fichier(pre)
    assert f.annee == "2026/2027" and f.classes == ["1APG-2APG-3APG"]
    assert sorted((m, ep, v) for _, _, _, _, m, ep, v in f.lignes) == [
        ("ar", "pre", "حرف"), ("fr", "pre", "débutant"), ("ma", "pre", "رقمان")]
    assert not any("مسألة" in a for a in f.alertes) and any("غائباً" in a for a in f.alertes)
    r = tarl.importer(base, [pre, post])
    assert r.eleves == 1
    v = {(m, ep): x for m, ep, x in base.execute(
        "SELECT matiere, epreuve, valeur FROM niveau_apprentissage WHERE code_massar='X000000001'")}
    assert v[("ar", "post")] == "كلمة" and v[("ma", "pre")] == "رقمان" and v[("fr", "post")] == "lettre"
    # «مسألة» أعلى مستوى في الرياضيات (قرار المدير 2026-11-30): إن أُشّر مع «جمع» اعتُمد «مسألة»
    from tests.fabrique_tarl import classeur_resultats_soutien as crs
    m = crs(tmp_path / "m.xlsx", [("X000000003", "تلميذ ج", "1APG", None, None, "مسألة", False)])
    assert [x[6] for x in tarl.lire_fichier(m).lignes] == ["مسألة"]
    assert tarl.rang("ma", "مسألة") == len(tarl.ECHELLES["ma"]) - 1
