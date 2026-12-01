"""الوضع الداكن وحجم الخط (طلب المدير 2026-12-01): تحويل أوراق الأنماط دون Qt."""

from idara.ui import affichage as af


def test_echelle():
    s = af.transformer("QLabel { font-size: 10pt; } #t { font-size:16px; }", echelle=1.3)
    assert "13.0pt" in s and "20.8px" in s
    assert af.transformer("font-size: 10pt;", echelle=1.0) == "font-size: 10pt;"


def test_sombre():
    s = af.transformer("#carte { background: #FFFFFF; color: #1F2A44; border: 1px solid #E4E2DD; }", sombre=True)
    fond = af._HEX.findall(s.split("background:")[1])[0]
    texte = af._HEX.findall(s.split("color:")[1])[0]
    assert af.luminance("#" + fond) < 0.05 and af.luminance("#" + texte) > 0.4
    # زر ملون: الخلفية والنص لا يتغيران
    b = "QPushButton { background: #D97706; color: white; }"
    assert af.transformer(b, sombre=True) == b
    # شارة صفراء بنص داكن: يبقى النص داكناً
    j = af.transformer("background:#F3D27A; color:#0B1C2C;", sombre=True)
    assert "#0B1C2C" in j
    # نص دون خلفية (على خلفية الصفحة الداكنة): يُفتَّح
    assert af.luminance("#" + af._HEX.findall(af.transformer("color:#0F172A;", sombre=True))[0]) > 0.4
    # تدرج فاتح
    g = af.transformer("background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #FFFFFF, stop:1 #F6F5F1);",
                       sombre=True)
    assert all(af.luminance("#" + c) < 0.1 for c in af._HEX.findall(g))


def test_preferences():
    assert af.lire_preferences({}) == (False, 1.0)
    assert af.lire_preferences({"mode_sombre": True, "echelle_police": 1.15}) == (True, 1.15)
    assert af.lire_preferences({"echelle_police": "x"}) == (False, 1.0)
    assert af.lire_preferences({"echelle_police": 5}) == (False, 1.0)
