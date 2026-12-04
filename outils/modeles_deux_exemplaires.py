"""يبني قالبي «إيصال باستلام شهادة طبية» و«ورقة إرسال» على طريقة استدعاء ولي الأمر (طلب المدير 2026-12-04):
ورقة أفقية فيها نسختان متطابقتان يفصل بينهما خط القص، في صفحة واحدة. الحقول هي حقول القالبين السابقين نفسها.
ترويسة المؤسسة في كل نسخة (صورة IDARA_ENTETE تعوضها ترويسة المؤسسة عند التوليد).
الاستعمال: python outils/modeles_deux_exemplaires.py
"""

from __future__ import annotations

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(RACINE / "outils"))

from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Cm, Pt, RGBColor  # noqa: E402

from idara.services.docs_association import _bidi, _cellule, _nouveau, _ombre, para, tableau  # noqa: E402
from modele_convocation import _bord_cellule, _espace, _ligne, _sans_bords  # noqa: E402
from modeles_rh import _entete  # noqa: E402

MODELES = RACINE / "idara" / "resources" / "modeles"
LARGEUR = 12.9
BLEU = "1E3A8A"


def _vider(c) -> None:
    c.paragraphs[0]._element.getparent().remove(c.paragraphs[0]._element)


def _bandeau(cellule, texte: str, largeur: float = 8.0) -> None:
    b = tableau(cellule, 1, 1, bordures=False, largeurs=[largeur])
    _cellule(b.cell(0, 0), texte, True, 15)
    _bord_cellule(b.cell(0, 0), {k: ("single", 4, BLEU) for k in ("top", "left", "bottom", "right")})
    _ombre(b.cell(0, 0), BLEU)
    for r in b.cell(0, 0).paragraphs[0].runs:
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)


def _etiquette(cellule, texte: str) -> None:
    p = _ligne(cellule, [(texte, False)], 8.5, apres=0)
    p.runs[0].font.color.rgb = RGBColor(0x6B, 0x72, 0x80)


def _page(construire_copie, etiquettes: tuple[str, str]):
    d = _nouveau(paysage=True)
    s = d.sections[0]
    for m in ("left_margin", "right_margin"):
        setattr(s, m, Cm(1.1))
    for m in ("top_margin", "bottom_margin"):
        setattr(s, m, Cm(0.8))
    t = tableau(d, 1, 3, bordures=False, largeurs=[LARGEUR + 0.2, 1.0, LARGEUR + 0.2])
    _sans_bords(t)
    for c, et in ((t.cell(0, 0), etiquettes[0]), (t.cell(0, 2), etiquettes[1])):
        _vider(c)
        construire_copie(c)
        _etiquette(c, et)
    m = t.cell(0, 1)
    _bord_cellule(m, {"top": ("nil", 0, "auto"), "bottom": ("nil", 0, "auto"),
                      "left": ("dashed", 6, "6B7280"), "right": ("nil", 0, "auto")})
    _vider(m)
    p = para(m, "✂", centre=True, apres=0)
    p.runs[0].font.color.rgb = RGBColor(0x6B, 0x72, 0x80)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _bidi(p)
    _resserrer_vides(d)
    return d


def _resserrer_vides(d) -> None:
    """الفقرات الفارغة التي يضيفها python-docx بعد كل جدول داخل خلية: تُصغَّر حتى لا تفتح فراغات."""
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


# ---------- إيصال باستلام شهادة طبية ----------

def _copie_recu(c) -> None:
    _entete(c, 11.5)
    _bandeau(c, "إيصال باستلام شهادة طبية")
    _espace(c, 8)
    lignes = [
        [("{{ana_mouwaqqi}}: ", True), ("{{directeur}}", False)],
        [("{{bisifati}} ل", True), ("{{etablissement}}", False)],
        [("أشهد أني تسلمت بتاريخ: ", True), ("{{date_reception}}", False)],
        [("من طرف السيد(ة): ", True), ("{{deposant}}", False)],
        [("شهادة طبية مسلمة من طرف ", True), ("{{medecin}}", False)],
        [("التخصص: ", True), ("{{specialite}}", False)],
        [("مدتها: ", True), ("{{duree}}", False), ("     ابتداء من: ", True), ("{{du}}", False)],
        [("تتعلق {{bi_sayyid}}: ", True), ("{{nom_complet}}", False), ("     الرقم المالي: ", True),
         ("{{ppr}}", False)],
        [("الإطار: ", True), ("{{cadre}}", False), ("     مادة التدريس: ", True), ("{{matiere}}", False)],
        [("العنوان الشخصي: ", True), ("{{adresse}}", False)],
        [("ملاحظات: ", True), ("{{remarques}}", False)],
    ]
    for l in lignes:
        _ligne(c, l, 12, apres=4)
    _espace(c, 6)
    _ligne(c, [("حرر بتاريخ: ", True), ("{{date_reception}}", False)], 11.5, apres=6)
    t = tableau(c, 1, 2, bordures=False, largeurs=[6.45, 6.45])
    _sans_bords(t)
    a, b = t.cell(0, 0), t.cell(0, 1)
    _cellule(a, "توقيع المدلي(ة) بالشهادة الطبية", True, 11)
    para(a, "رقم بطاقته(ها) الوطنية: {{deposant_cin}}", taille=10, centre=True, apres=0)
    para(a, "{{deposant_bas}}", taille=10, centre=True, apres=0)
    _cellule(b, "توقيع وخاتم الرئيس(ة) المباشر(ة)", True, 11)
    for x in (a, b):
        for _ in range(3):
            para(x, "", taille=9, apres=0)


def recu_certificat() -> Path:
    d = _page(_copie_recu, ("نسخة المدلي(ة) بالشهادة", "نسخة الإدارة"))
    chemin = MODELES / "recu_certificat.docx"
    d.save(chemin)
    return chemin


# ---------- ورقة الإرسال ----------

def _copie_bordereau(c) -> None:
    _entete(c, 11.5)
    t = tableau(c, 1, 2, bordures=False, largeurs=[7.4, 5.5])
    _sans_bords(t)
    a, b = t.cell(0, 0), t.cell(0, 1)
    _vider(a)
    _ligne(a, [("{{ville}} في: ", False), ("{{date_redaction}}", True)], 11, apres=2)
    _ligne(a, [("من ", False), ("{{mudir}} {{etablissement}}", True)], 11, apres=2)
    _ligne(a, [("إلى ", False), ("{{destinataire}}", True)], 11, apres=0)
    _ligne(a, [("{{dest_service}}", False)], 10.5, apres=0)
    _ligne(a, [("{{dest_bureau}}", False)], 10.5, apres=0)
    _vider(b)
    boite = tableau(b, 1, 1, bordures=True, largeurs=[5.2])
    x = boite.cell(0, 0)
    _vider(x)
    _ligne(x, [("سجل تحت عدد: ", True), ("{{numero}}", False)], 10, apres=2)
    _ligne(x, [("بتاريخ: ", True), ("{{date_enregistrement}}", False)], 10, apres=0)
    _espace(c, 8)
    _bandeau(c, "ورقة إرسال", 6.0)
    _espace(c, 8)
    # سطر لكل وثيقة: الوثيقة وعدد نسخها متقابلان دائماً، والسطر الفارغ يُحذف عند التوليد
    t = tableau(c, 11, 3, bordures=True, largeurs=[7.6, 2.5, 2.8])
    for j, e in enumerate(("نوع الإرسالية", "عدد المرفقات", "ختم وتوقيع المدير")):
        _cellule(t.cell(0, j), e, True, 11)
        _ombre(t.cell(0, j), "E8EEF7")
    _cellule(t.cell(1, 0), "تجدون رفقته:", True, 11, centre=False)
    _cellule(t.cell(1, 1), "", False, 11)
    for i in range(1, 9):
        _cellule(t.cell(i + 1, 0), "{{piece_%d}}" % i, False, 11, centre=False)
        _cellule(t.cell(i + 1, 1), "{{nb_%d}}" % i, False, 11)
    # سطر أخير فارغ لا يُحذف: مكان الختم والتوقيع يبقى كافياً ولو كانت الوثائق قليلة
    _cellule(t.cell(10, 0), "", False, 11)
    _cellule(t.cell(10, 1), "", False, 11)
    trpr = t.rows[10]._tr.get_or_add_trPr()
    h = OxmlElement("w:trHeight")
    h.set(qn("w:val"), str(int(3.2 * 567)))
    h.set(qn("w:hRule"), "atLeast")
    trpr.append(h)
    sig = t.cell(1, 2).merge(t.cell(10, 2))
    for x in list(sig.paragraphs)[1:]:
        x._element.getparent().remove(x._element)
    for i in range(1, 11):   # خطوط داخلية خفيفة بين أسطر الوثائق
        for j in (0, 1):
            _bord_cellule(t.cell(i, j), {"top": ("dotted", 4, "9CA3AF"), "bottom": ("dotted", 4, "9CA3AF")})
    _espace(c, 6)


def bordereau_envoi() -> Path:
    d = _page(_copie_bordereau, ("نسخة المرسل إليه", "نسخة المؤسسة"))
    chemin = MODELES / "bordereau_envoi.docx"
    d.save(chemin)
    return chemin


if __name__ == "__main__":
    print(recu_certificat())
    print(bordereau_envoi())
    _ = Pt
