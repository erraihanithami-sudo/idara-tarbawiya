"""مظاهر البرنامج: كل نص مكتوب على خلفيته بتباين 4.5:1 على الأقل (WCAG AA)."""

import pytest

from idara.ui.palettes import NOMS_THEMES, PAIRES_TEXTE, PALETTES, contraste


@pytest.mark.parametrize("nom", list(PALETTES))
def test_contraste_palettes(nom):
    p = PALETTES[nom]
    for texte, fond in PAIRES_TEXTE:
        assert contraste(p[texte], p[fond]) >= 4.5, (nom, texte, fond, round(contraste(p[texte], p[fond]), 2))


def test_palettes_completes():
    cles = set(PALETTES["classique"])
    assert all(set(p) == cles for p in PALETTES.values()) and set(NOMS_THEMES) == set(PALETTES)


def test_asri_par_defaut():
    """طلب المدير 2026-12-03: المظهر العصري عاماً؛ الليلي والذهبي ورحاب والمغربي باقية للاختيار."""
    from idara.ui.palettes import STYLE_BOUTONS_DEFAUT, STYLES_BOUTONS, THEME_DEFAUT
    assert THEME_DEFAUT == "asri" and list(NOMS_THEMES)[0] == "asri" and not PALETTES["asri"]["LUXE"]
    assert STYLE_BOUTONS_DEFAUT in STYLES_BOUTONS and len(STYLES_BOUTONS) == 5
    pytest.importorskip("PySide6")
    from idara.ui import theme
    try:
        theme.STYLE_BOUTONS = None
        theme.appliquer("asri")
        assert theme.style_boutons() == STYLE_BOUTONS_DEFAUT and "#puceCarte" in theme.FEUILLE_STYLE
        theme.appliquer("layali")
        assert theme.style_boutons() == "ornee" and "#puceCarte" not in theme.FEUILLE_STYLE
        theme.STYLE_BOUTONS = "capsules"
        assert theme.style_boutons() == "capsules"
    finally:
        theme.STYLE_BOUTONS = None
        theme.appliquer(THEME_DEFAUT)
    assert "layali" in NOMS_THEMES
    p = PALETTES["layali"]
    assert p["LUXE"] and p["HERO_FOND"] == "#0B1C2C" and p["HERO_FOND2"] == "#1F3B57" and p["NAV_MOTIF"] == "#C9A04A"
    assert not any(PALETTES[n]["LUXE"] for n in PALETTES if n != "layali")


def test_rihab_disponible():
    """هوية «الشامل في الإدارة التربوية بالمغرب» (اختيار المدير 2026-11-13)، والمغربي يبقى متاحاً."""
    from idara.ui.palettes import THEME_DEFAUT
    assert THEME_DEFAUT != "rihab" and PALETTES["rihab"]["POLICE_TITRE"] == "El Messiri"
    assert PALETTES["rihab"]["NAV_FOND"] == "#2E3192" and PALETTES["maghribi"]["POLICE_TITRE"] == "Amiri"


def test_marque_geometrie():
    from idara import marque
    for pts in (marque.ARC_EXTERIEUR, marque.ARC_INTERIEUR):
        assert all(0 <= x <= 256 and 0 <= y <= 256 for x, y in pts)
        assert min(y for _, y in pts) < 120          # القوس يعلو الباب
        xs = [x for x, _ in pts]
        assert max(xs) - min(xs) > (pts[-1][0] - pts[0][0])   # حدوة: أعرض من قاعدتها
    assert marque.couleurs(True)["tuile"] == "#FFFFFF" and marque.couleurs()["tuile"] == marque.MAJORELLE
