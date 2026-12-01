"""الوضع الداكن وحجم الخط (طلب المدير 2026-12-01، فكرة من Le Gestionnaire 1.9.8 ومبرمجة بطريقتنا).

البرنامج يكتب ألوانه في أوراق الأنماط (Qt Style Sheets) في عشرات المواضع. بدل تعديلها واحدة واحدة،
تمر كل ورقة نمط عبر transformer() قبل تطبيقها:
- حجم الخط: كل «font-size» يُضرب في المعامل المختار.
- الوضع الداكن: الخلفيات الفاتحة تصير داكنة بنفس الصبغة، والنصوص الداكنة تصير فاتحة، والحدود الفاتحة تخفت.
  الخلفيات الملونة المتوسطة (الأزرار والشارات) تبقى كما هي، ويبقى نصها كما هو كي لا يضيع التباين.
الدوال هنا دون Qt حتى تُختبر وحدها؛ ربطها بالواجهة في installer().
"""

from __future__ import annotations

import colorsys
import re

ECHELLES = {"صغير": 0.9, "عادي": 1.0, "كبير": 1.15, "كبير جداً": 1.3}

_HEX = re.compile(r"#([0-9A-Fa-f]{6}|[0-9A-Fa-f]{3})\b")
_TAILLE = re.compile(r"(font-size\s*:\s*)([0-9.]+)\s*(pt|px)", re.I)
_BLOC = re.compile(r"\{([^{}]*)\}")
_NOMMES = {"white": "#FFFFFF", "black": "#000000"}


def _rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))  # type: ignore[return-value]


def _hex(r: float, g: float, b: float) -> str:
    return "#" + "".join(f"{max(0, min(255, round(x * 255))):02X}" for x in (r, g, b))


def luminance(h: str) -> float:
    """الإضاءة النسبية (0 أسود، 1 أبيض)."""
    def lin(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = _rgb(h)
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def _avec_lumiere(h: str, l2: float, sat: float | None = None) -> str:
    r, g, b = _rgb(h)
    hh, l, s = colorsys.rgb_to_hls(r, g, b)
    return _hex(*colorsys.hls_to_rgb(hh, l2, s if sat is None else min(s, sat)))


def fond_sombre(h: str) -> str:
    """خلفية فاتحة → داكنة بنفس الصبغة (الأبيض → كحلي داكن)."""
    lum = luminance(h)
    if lum < 0.55:
        return h
    r, g, b = _rgb(h)
    hh, l, s = colorsys.rgb_to_hls(r, g, b)
    if s > 0.5 and lum < 0.8:   # لون صريح (ذهبي الشارات): يبقى هوية للبرنامج
        return h
    if s < 0.08 or l > 0.9:   # أبيض أو عاجي أو رمادي: كحلي البرنامج (لا زيتوني)
        hh, s = 0.6, 0.35
    return _hex(*colorsys.hls_to_rgb(hh, 0.11 + (1 - l) * 0.6, min(s, 0.3)))


def texte_clair(h: str) -> str:
    """نص داكن → فاتح بنفس الصبغة."""
    r, g, b = _rgb(h)
    hh, l, s = colorsys.rgb_to_hls(r, g, b)
    if l >= 0.55:
        return h
    return _hex(*colorsys.hls_to_rgb(hh, 0.88 - l * 0.35 if s < 0.25 else 0.78, s))


def bord_sombre(h: str) -> str:
    return _avec_lumiere(h, 0.30, 0.35) if luminance(h) > 0.45 else h


def _remplacer(valeur: str, f) -> str:
    for nom, code in _NOMMES.items():
        valeur = re.sub(rf"(?<![\w-]){nom}(?![\w-])", code, valeur)
    return _HEX.sub(lambda m: f(m.group(0)), valeur)


def _bloc_sombre(bloc: str) -> str:
    decl = [d for d in bloc.split(";")]
    fond_final = None
    sortie = []
    for d in decl:
        if ":" not in d:
            sortie.append(d)
            continue
        prop, val = d.split(":", 1)
        p = prop.strip().lower()
        if p in ("background", "background-color", "alternate-background-color", "selection-background-color") \
                or p.startswith("gridline"):
            val = _remplacer(val, fond_sombre)
            codes = _HEX.findall(val)
            if codes and p in ("background", "background-color"):
                fond_final = min(luminance("#" + c) for c in codes)
        elif p.startswith("border"):
            val = _remplacer(val, bord_sombre)
        sortie.append(f"{prop}:{val}")
    # النص: يُفتَّح إلا إذا بقيت الخلفية فاتحة أو ملونة (زر أو شارة)
    if fond_final is None or fond_final < 0.2:
        res = []
        for d in sortie:
            if ":" in d and d.split(":", 1)[0].strip().lower() in ("color", "selection-color"):
                prop, val = d.split(":", 1)
                d = f"{prop}:{_remplacer(val, texte_clair)}"
            res.append(d)
        sortie = res
    return ";".join(sortie)


def transformer(feuille: str, sombre: bool = False, echelle: float = 1.0) -> str:
    if not feuille:
        return feuille
    if echelle and abs(echelle - 1.0) > 1e-3:
        feuille = _TAILLE.sub(lambda m: f"{m.group(1)}{float(m.group(2)) * echelle:.1f}{m.group(3)}", feuille)
    if sombre:
        if "{" in feuille:
            feuille = _BLOC.sub(lambda m: "{" + _bloc_sombre(m.group(1)) + "}", feuille)
        else:
            feuille = _bloc_sombre(feuille)
    return feuille


# ---------- الربط بالواجهة ----------

ETAT = {"sombre": False, "echelle": 1.0}


def lire_preferences(cfg: dict) -> tuple[bool, float]:
    e = cfg.get("echelle_police", 1.0)
    try:
        e = float(e)
    except (TypeError, ValueError):
        e = 1.0
    return bool(cfg.get("mode_sombre")), e if 0.8 <= e <= 1.5 else 1.0


def installer(app, sombre: bool, echelle: float) -> None:
    """يُستدعى مرة واحدة عند الإقلاع، قبل إنشاء النوافذ."""
    ETAT.update(sombre=sombre, echelle=echelle)
    if not sombre and abs(echelle - 1.0) < 1e-3:
        return
    from PySide6.QtGui import QColor, QFont, QPalette
    from PySide6.QtWidgets import QApplication, QWidget

    orig_w = QWidget.setStyleSheet
    orig_a = QApplication.setStyleSheet

    def w_style(self, s):   # noqa: ANN001
        orig_w(self, transformer(s, sombre, echelle))

    def a_style(self, s):   # noqa: ANN001
        orig_a(self, transformer(s, sombre, echelle))
    QWidget.setStyleSheet = w_style
    QApplication.setStyleSheet = a_style
    if abs(echelle - 1.0) > 1e-3:
        orig_p, orig_pf = QFont.setPointSize, QFont.setPointSizeF
        QFont.setPointSize = lambda self, n: orig_pf(self, max(1.0, n * echelle))
        QFont.setPointSizeF = lambda self, n: orig_pf(self, max(1.0, n * echelle))
        _ = orig_p
    if sombre:
        pal = QPalette()
        for role, c in ((QPalette.Window, "#141C2B"), (QPalette.Base, "#1B2536"), (QPalette.AlternateBase, "#212C40"),
                        (QPalette.Text, "#E6EAF2"), (QPalette.WindowText, "#E6EAF2"), (QPalette.Button, "#1F2A3D"),
                        (QPalette.ButtonText, "#E6EAF2"), (QPalette.ToolTipBase, "#1F2A3D"),
                        (QPalette.ToolTipText, "#E6EAF2"), (QPalette.PlaceholderText, "#8A94A8"),
                        (QPalette.Highlight, "#3B5B8C"), (QPalette.HighlightedText, "#FFFFFF")):
            pal.setColor(role, QColor(c))
        app.setPalette(pal)
