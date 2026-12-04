"""يبني قالب «استدعاء ولي الأمر» على نموذج المدير (2026-11-29): ورقة أفقية فيها نسختان متطابقتان من الاستدعاء
يفصل بينهما خط القص (نسخة للولي ونسخة تُرجع موقعة)، برأس مراسلات المملكة المغربية ومعطيات المؤسسة.
تلميذ واحد في كل صفحة (cases_par_page = 1): كل حقول التلميذ بلاحقة _1.
الاستعمال: python outils/modele_convocation.py
"""

from __future__ import annotations

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Cm, Pt, RGBColor  # noqa: E402

from idara.services.docs_association import _cellule, _nouveau, _ombre, _rtl_run, _bidi, para, tableau  # noqa: E402

SORTIE = RACINE / "idara" / "resources" / "modeles" / "convocation_parent.docx"
BLEU = "1E3A8A"
LARGEUR = 12.9   # عرض النسخة الواحدة (سم)


def _bord_cellule(cellule, cotes: dict[str, tuple[str, int, str]]) -> None:
    """cotes: {"top": ("single", 8, "000000"), ...}"""
    tcpr = cellule._tc.get_or_add_tcPr()
    b = OxmlElement("w:tcBorders")
    for cote, (val, sz, coul) in cotes.items():
        e = OxmlElement(f"w:{cote}")
        e.set(qn("w:val"), val)
        e.set(qn("w:sz"), str(sz))
        e.set(qn("w:color"), coul)
        b.append(e)
    tcpr.append(b)


def _sans_bords(t) -> None:
    for row in t.rows:
        for c in row.cells:
            _bord_cellule(c, {k: ("nil", 0, "auto") for k in ("top", "left", "bottom", "right")})


def _espace(conteneur, pt: float = 3) -> None:
    """فاصل صغير بين الجداول: فقرة فارغة بخط صغير جداً (Word يشترط فقرة بين جدولين)."""
    p = para(conteneur, "", apres=0)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.line_spacing = Pt(pt)
    rpr = OxmlElement("w:rPr")
    for tag in ("w:sz", "w:szCs"):
        e = OxmlElement(tag)
        e.set(qn("w:val"), "2")
        rpr.append(e)
    p._element.get_or_add_pPr().append(rpr)


def _filet(conteneur, epaisseur: int = 18) -> None:
    """خط أفقي غليق تحت الرأس."""
    p = para(conteneur, "", apres=3)
    p.paragraph_format.line_spacing = Pt(2)
    ppr = p._element.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    e = OxmlElement("w:bottom")
    e.set(qn("w:val"), "single")
    e.set(qn("w:sz"), str(epaisseur))
    e.set(qn("w:color"), "1F2937")
    bdr.append(e)
    ppr.insert(0, bdr)   # ترتيب المخطط: pBdr قبل bidi وspacing


def _ligne(conteneur, morceaux: list[tuple[str, bool]], taille=10.5, centre=False, apres=2):
    p = para(conteneur, "", centre=centre, apres=apres)
    for texte, gras in morceaux:
        _rtl_run(p.add_run(texte), gras, taille)
    return p


def _marges_cellule(t, haut=40, cote=80) -> None:
    tblpr = t._tbl.tblPr
    m = OxmlElement("w:tblCellMar")
    for c, v in (("top", haut), ("bottom", haut), ("start", cote), ("end", cote), ("left", cote), ("right", cote)):
        e = OxmlElement(f"w:{c}")
        e.set(qn("w:w"), str(v))
        e.set(qn("w:type"), "dxa")
        m.append(e)
    tblpr.append(m)


def copie(cellule) -> None:
    cellule.paragraphs[0]._element.getparent().remove(cellule.paragraphs[0]._element)
    # الرأس: يميناً المراسلة الرسمية، ويساراً إطار رمز مسار
    t = tableau(cellule, 1, 2, bordures=False, largeurs=[8.6, 4.3])
    _sans_bords(t)
    d = t.cell(0, 0)
    d.paragraphs[0]._element.getparent().remove(d.paragraphs[0]._element)
    _ligne(d, [("المملكة المغربية", True)], 11, apres=0)
    _ligne(d, [("وزارة التربية الوطنية والتعليم الأولي والرياضة", True)], 10.5, apres=1)
    for champ in ("{{academie}}", "{{direction}}"):
        _ligne(d, [(champ, False)], 9.5, apres=0)
    _ligne(d, [("المؤسسة: ", False), ("{{etablissement}}", True)], 9.5, apres=0)
    _ligne(d, [("الموسم الدراسي: ", False), ("{{annee_scolaire}}", True)], 9.5, apres=0)
    g = t.cell(0, 1)
    g.paragraphs[0]._element.getparent().remove(g.paragraphs[0]._element)
    boite = tableau(g, 2, 1, bordures=True, largeurs=[4.0])
    _cellule(boite.cell(0, 0), "رمز مسار", True, 9.5)
    _ombre(boite.cell(0, 0), "F1F5F9")
    _cellule(boite.cell(1, 0), "{{code_1}}", True, 12)
    _filet(cellule)
    _ligne(cellule, [("الرقم: ", True), ("{{numero_1}}", False)], 9.5, apres=4)
    # شريط العنوان
    b = tableau(cellule, 1, 1, bordures=False, largeurs=[6.6])
    _cellule(b.cell(0, 0), "استدعاء ولي {{tilmidh_1}}", True, 17)
    _bord_cellule(b.cell(0, 0), {k: ("single", 4, BLEU) for k in ("top", "left", "bottom", "right")})
    _ombre(b.cell(0, 0), BLEU)   # ترتيب المخطط: tcBorders قبل shd
    for r in b.cell(0, 0).paragraphs[0].runs:
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    _espace(cellule, 7)
    # الولي والعنوان
    t = tableau(cellule, 1, 2, bordures=False, largeurs=[6.3, 6.6])
    _sans_bords(t)
    for c, morceaux in ((t.cell(0, 0), [("ولي {{tilmidh_1}}: ", False), ("{{wali_1}}", True)]),
                        (t.cell(0, 1), [("العنوان: ", False), ("{{adresse_1}}", True)])):
        c.paragraphs[0]._element.getparent().remove(c.paragraphs[0]._element)
        _ligne(c, morceaux, 11.5, apres=0)
    _espace(cellule, 7)
    # جدول التلميذ والموعد
    entetes = ["اسم ونسب {{tilmidh_1}}", "المستوى", "القسم", "تاريخ الحضور", "الساعة", "عدد الاستدعاءات"]
    valeurs = ["{{eleve_1}}", "{{niveau_1}}", "{{classe_1}}", "{{date_rdv_1}}", "{{heure_1}}", "{{nombre_1}}"]
    t = tableau(cellule, 2, 6, bordures=True, largeurs=[2.9, 1.9, 1.7, 2.3, 1.5, 2.6])
    _marges_cellule(t)
    for j, (e, v) in enumerate(zip(entetes, valeurs)):
        _cellule(t.cell(0, j), e, True, 9)
        _ombre(t.cell(0, j), "E8EEF7")
        _cellule(t.cell(1, j), v, j == 0, 9.5)
    _espace(cellule, 8)
    _ligne(cellule, [("نرجو منكم التفضل بالحضور إلى مقر المؤسسة لمقابلة الإدارة بخصوص وضعية {{ibn_1}}، "
                      "وذلك للأسباب التالية:", True)], 11.5, apres=6)
    # موضوع الاستدعاء
    t = tableau(cellule, 1, 1, bordures=True, largeurs=[LARGEUR])
    c = t.cell(0, 0)
    c.paragraphs[0]._element.getparent().remove(c.paragraphs[0]._element)
    _ligne(c, [("موضوع الاستدعاء:", True)], 11.5, apres=4)
    cases = [("{{m_absence_1}}", "الغياب المتكرر"), ("{{m_retard_1}}", "التأخر المتكرر"),
             ("{{m_discipline_1}}", "عدم الانضباط"), ("{{m_resultats_1}}", "ضعف النتائج الدراسية"),
             ("{{m_outils_1}}", "عدم إحضار الأدوات المدرسية"), ("{{m_autre_1}}", "{{autre_1}}")]
    g = tableau(c, 3, 2, bordures=False, largeurs=[6.2, 6.2])
    _sans_bords(g)
    for n, (case, lib) in enumerate(cases):
        cc = g.cell(n // 2, n % 2)
        cc.paragraphs[0]._element.getparent().remove(cc.paragraphs[0]._element)
        p = _ligne(cc, [(case + "  ", True), (lib, False)], 11.5, apres=3)
        p.runs[0].font.color.rgb = RGBColor(0x1E, 0x3A, 0x8A)
        p.runs[0].font.size = Pt(13)
    _espace(c, 2)
    _espace(cellule, 7)
    _ligne(cellule, [("يرجى الالتزام بالموعد المحدد، وفي حالة التعذر يرجى إعلام الإدارة مسبقاً.", False)], 10.5,
           apres=6)
    _filet(cellule, 4)
    _ligne(cellule, [("حرر بـ ", False), ("{{ville}}", True), (" في: ", False), ("{{date_redaction}}", True)], 10,
           apres=6)
    # التوقيعات
    t = tableau(cellule, 1, 2, bordures=False, largeurs=[6.45, 6.45])
    _sans_bords(t)
    for c, (titre, sous) in ((t.cell(0, 0), ("توقيع ولي {{tilmidh_1}}", "(اطلع عليه وسجل حضوره)")),
                             (t.cell(0, 1), ("{{mudir_moassasa}}", "(الخاتم والتوقيع)"))):
        _cellule(c, titre, True, 12)
        para(c, sous, taille=9, centre=True, apres=0)
        for _ in range(3):
            para(c, "", taille=9, apres=0)


def construire() -> Path:
    d = _nouveau(paysage=True)
    s = d.sections[0]
    for m in ("left_margin", "right_margin"):
        setattr(s, m, Cm(1.1))
    for m in ("top_margin", "bottom_margin"):   # هامش أصغر: النسختان في صفحة واحدة دون صفحة ثانية (2026-12-03)
        setattr(s, m, Cm(0.8))
    t = tableau(d, 1, 3, bordures=False, largeurs=[LARGEUR + 0.2, 1.0, LARGEUR + 0.2])
    _sans_bords(t)
    copie(t.cell(0, 0))
    copie(t.cell(0, 2))
    # خط القص في الوسط
    m = t.cell(0, 1)
    _bord_cellule(m, {"top": ("nil", 0, "auto"), "bottom": ("nil", 0, "auto"),
                      "left": ("dashed", 6, "6B7280"), "right": ("nil", 0, "auto")})
    m.paragraphs[0]._element.getparent().remove(m.paragraphs[0]._element)
    p = para(m, "✂", centre=True, apres=0)
    p.runs[0].font.color.rgb = RGBColor(0x6B, 0x72, 0x80)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _bidi(p)
    # الفقرات الفارغة التي يضيفها python-docx بعد كل جدول داخل خلية: تُصغَّر حتى لا تفتح فراغات
    for e in d.element.body.iter(qn("w:p")):
        if len(e) == 0:
            ppr = OxmlElement("w:pPr")
            sp = OxmlElement("w:spacing")
            for k, val in (("w:before", "0"), ("w:after", "0"), ("w:line", "40"), ("w:lineRule", "exact")):
                sp.set(qn(k), val)
            ppr.append(sp)
            rpr = OxmlElement("w:rPr")
            for tag in ("w:sz", "w:szCs"):
                x = OxmlElement(tag)
                x.set(qn("w:val"), "2")
                rpr.append(x)
            ppr.append(rpr)
            e.append(ppr)
    d.save(SORTIE)
    return SORTIE


if __name__ == "__main__":
    print(construire())
