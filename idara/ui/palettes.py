"""ألوان مظاهر البرنامج (اقتراح المدير 2026-11-06)، دون Qt حتى تُختبر وحدها."""

PALETTES = {
    "classique": dict(
        HERO_FOND="#1F2A44", HERO_FOND2="#0B5F58", HERO_TEXTE="#FFFFFF", HERO_TEXTE2="#D9E4EE",
        MARINE="#1F2A44", SARCELLE="#0E9688", MENTHE="#5EE6D3", VIOLET="#7C3AED", BLEU="#2563EB",
        ROSE="#DB2777", ORANGE="#D97706", VERT="#0B7A6F", VERT_FONCE="#1F2A44", VERT_CLAIR="#DDF1EC",
        ROUGE="#DB2777", ROUGE_TEXTE="#9D174D", ROUGE_CLAIR="#FCE8F1", PLATRE="#F6F5F1", BLANC="#FFFFFF",
        ENCRE="#1F2A44", GRIS="#5A6172", LIGNE="#E4E2DD", BORDURE_CHAMP="#4B5468", BORDURE_CARTE="#7A8191",
        # الشريط الجانبي
        NAV_FOND="#FFFFFF", NAV_FOND2="#FFFFFF", NAV_TEXTE="#1F2A44", NAV_TEXTE2="#5A6172",
        NAV_ACTIF="#DDF1EC", NAV_ACCENT="#0B7A6F", NAV_SURVOL="#F6F5F1", NAV_BORD="#7A8191",
        NAV_SOMBRE=False, NAV_MOTIF="#0B7A6F", BADGE_FOND="#E4E2DD", BADGE_TEXTE="#1F2A44",
        RECHERCHE_FOND="#FFFFFF", RECHERCHE_TEXTE="#1F2A44",
        NAV_TEXTE_ACTIF="#1F2A44", ENTETE_FOND="#F6F5F1", ENTETE_TEXTE="#1F2A44", FOCUS="#0B7A6F",
        LUXE=False, TITRE_SOULIGNE="", POLICE="IBM Plex Sans Arabic", POLICE_TITRE="IBM Plex Sans Arabic"),
    "marine": dict(
        HERO_FOND="#0B1F4D", HERO_FOND2="#1A3F8F", HERO_TEXTE="#FFFFFF", HERO_TEXTE2="#D3DEF5",
        MARINE="#0F1E3D", SARCELLE="#0E9688", MENTHE="#5EE6D3", VIOLET="#7C3AED", BLEU="#2563EB",
        ROSE="#DB2777", ORANGE="#D97706", VERT="#1D4ED8", VERT_FONCE="#0F1E3D", VERT_CLAIR="#DCE7FB",
        ROUGE="#DB2777", ROUGE_TEXTE="#9D174D", ROUGE_CLAIR="#FCE8F1", PLATRE="#EAF1FB", BLANC="#FFFFFF",
        ENCRE="#0F1E3D", GRIS="#4F5B73", LIGNE="#D5DEEC", BORDURE_CHAMP="#3E4C6B", BORDURE_CARTE="#8C9AB5",
        NAV_FOND="#0B1F4D", NAV_FOND2="#12317A", NAV_TEXTE="#FFFFFF", NAV_TEXTE2="#C9D6F2",
        NAV_ACTIF="#24417F", NAV_ACCENT="#F2B544", NAV_SURVOL="#183A82", NAV_BORD="#0B1F4D",
        NAV_SOMBRE=True, NAV_MOTIF="#8FB0F0", BADGE_FOND="#2C4A8C", BADGE_TEXTE="#FFFFFF",
        RECHERCHE_FOND="#1A3570", RECHERCHE_TEXTE="#FFFFFF",
        NAV_TEXTE_ACTIF="#FFFFFF", ENTETE_FOND="#EAF1FB", ENTETE_TEXTE="#0F1E3D", FOCUS="#1D4ED8",
        LUXE=False, TITRE_SOULIGNE="", POLICE="IBM Plex Sans Arabic", POLICE_TITRE="IBM Plex Sans Arabic"),
    "violet": dict(
        HERO_FOND="#8E1457", HERO_FOND2="#5E1A7E", HERO_TEXTE="#FFFFFF", HERO_TEXTE2="#F6DDEB",
        MARINE="#3B0A45", SARCELLE="#0E9688", MENTHE="#5EE6D3", VIOLET="#7C3AED", BLEU="#2563EB",
        ROSE="#DB2777", ORANGE="#D97706", VERT="#7B2CBF", VERT_FONCE="#3B0A45", VERT_CLAIR="#F1E4FA",
        ROUGE="#DB2777", ROUGE_TEXTE="#9D174D", ROUGE_CLAIR="#FCE8F1", PLATRE="#FBEFF5", BLANC="#FFFFFF",
        ENCRE="#2A0A33", GRIS="#64506B", LIGNE="#EBD6E2", BORDURE_CHAMP="#5B3F66", BORDURE_CARTE="#A98BB2",
        NAV_FOND="#8E1457", NAV_FOND2="#5E1A7E", NAV_TEXTE="#FFFFFF", NAV_TEXTE2="#F6D9EA",
        NAV_ACTIF="#B0306F", NAV_ACCENT="#F7C948", NAV_SURVOL="#9C2366", NAV_BORD="#5E1A7E",
        NAV_SOMBRE=True, NAV_MOTIF="#F6B7D6", BADGE_FOND="#6E1E5E", BADGE_TEXTE="#FFFFFF",
        RECHERCHE_FOND="#7A1858", RECHERCHE_TEXTE="#FFFFFF",
        NAV_TEXTE_ACTIF="#FFFFFF", ENTETE_FOND="#FBEFF5", ENTETE_TEXTE="#3B0A45", FOCUS="#7B2CBF",
        LUXE=False, TITRE_SOULIGNE="", POLICE="IBM Plex Sans Arabic", POLICE_TITRE="IBM Plex Sans Arabic"),
    # المغربي: أخضر الزليج والذهبي على خلفية عاجية (نفس هوية تطبيق مصلحة التعمير، 2026-11-12)
    "maghribi": dict(
        HERO_FOND="#0E4634", HERO_FOND2="#07251B", HERO_TEXTE="#FFFFFF", HERO_TEXTE2="#E8D49C",
        MARINE="#0B3B2C", SARCELLE="#1E6B4A", MENTHE="#E8D49C", VIOLET="#7A4E8F", BLEU="#2E4FB5",
        ROSE="#B5462F", ORANGE="#B8862B", VERT="#0F5132", VERT_FONCE="#0B3B2C", VERT_CLAIR="#F6EDD3",
        ROUGE="#B5462F", ROUGE_TEXTE="#8E3422", ROUGE_CLAIR="#FBEAE5", PLATRE="#F7F3EA", BLANC="#FFFFFF",
        ENCRE="#1F2A24", GRIS="#55604F", LIGNE="#E4D9C3", BORDURE_CHAMP="#A8956B", BORDURE_CARTE="#D9CBAA",
        NAV_FOND="#0E4634", NAV_FOND2="#07251B", NAV_TEXTE="#F3EBD6", NAV_TEXTE2="#CFC6AE",
        NAV_ACTIF="#F6EDD3", NAV_ACCENT="#C9A44C", NAV_SURVOL="#165A43", NAV_BORD="#07251B",
        NAV_SOMBRE=True, NAV_MOTIF="#C9A44C", BADGE_FOND="#C9A44C", BADGE_TEXTE="#0B3B2C",
        RECHERCHE_FOND="#164F3C", RECHERCHE_TEXTE="#FFFFFF",
        NAV_TEXTE_ACTIF="#0B3B2C", ENTETE_FOND="#0B3B2C", ENTETE_TEXTE="#FFFFFF", FOCUS="#C9A44C",
        LUXE=False, TITRE_SOULIGNE="#C9A44C", POLICE="Tajawal", POLICE_TITRE="Amiri"),
    # رحاب: هوية «الشامل في الإدارة التربوية بالمغرب» (اختيار المدير 2026-11-13): أزرق ماجوريل والأصفر الليموني
    "rihab": dict(
        HERO_FOND="#2E3192", HERO_FOND2="#3B3FB6", HERO_TEXTE="#FFFFFF", HERO_TEXTE2="#F2C14E",
        MARINE="#1B1B3A", SARCELLE="#2F6B4F", MENTHE="#F2C14E", VIOLET="#6B4FA0", BLEU="#3B3FB6",
        ROSE="#B5462F", ORANGE="#B07A16", VERT="#3B3FB6", VERT_FONCE="#23266E", VERT_CLAIR="#E7E8F8",
        ROUGE="#B5462F", ROUGE_TEXTE="#8E3422", ROUGE_CLAIR="#FBEAE5", PLATRE="#F7F5F0", BLANC="#FFFFFF",
        ENCRE="#1B1B3A", GRIS="#4E5170", LIGNE="#E2DED4", BORDURE_CHAMP="#6B6E8C", BORDURE_CARTE="#D6D3E6",
        NAV_FOND="#2E3192", NAV_FOND2="#24277F", NAV_TEXTE="#FFFFFF", NAV_TEXTE2="#D6D8F5",
        NAV_ACTIF="#F2C14E", NAV_ACCENT="#F2C14E", NAV_SURVOL="#3B3FB6", NAV_BORD="#24277F",
        NAV_SOMBRE=True, NAV_MOTIF="#6E72D8", BADGE_FOND="#F2C14E", BADGE_TEXTE="#1B1B3A",
        RECHERCHE_FOND="#3B3FB6", RECHERCHE_TEXTE="#FFFFFF",
        NAV_TEXTE_ACTIF="#1B1B3A", ENTETE_FOND="#2E3192", ENTETE_TEXTE="#FFFFFF", FOCUS="#3B3FB6",
        LUXE=False, TITRE_SOULIGNE="#F2C14E", POLICE="IBM Plex Sans Arabic", POLICE_TITRE="El Messiri"),
    # الليلي والذهبي (طلب المدير 2026-11-20): مظهر صفحة «التواصل مع صاحب البرنامج» معمماً على كل الصفحات —
    # تدرج ليلي، إطار ذهبي مزدوج، نجوم زليج ذهبية، وعناوين ذهبية.
    "layali": dict(
        HERO_FOND="#0B1C2C", HERO_FOND2="#1F3B57", HERO_TEXTE="#FFFFFF", HERO_TEXTE2="#F3D27A",
        MARINE="#0B1C2C", SARCELLE="#1E6B66", MENTHE="#F3D27A", VIOLET="#6B4FA0", BLEU="#2C5378",
        ROSE="#B5462F", ORANGE="#B07A16", VERT="#1F3B57", VERT_FONCE="#0B1C2C", VERT_CLAIR="#F6EDD3",
        ROUGE="#B5462F", ROUGE_TEXTE="#8E3422", ROUGE_CLAIR="#FBEAE5", PLATRE="#F7F4EC", BLANC="#FFFFFF",
        ENCRE="#14202E", GRIS="#4E5A68", LIGNE="#E6DCC6", BORDURE_CHAMP="#8C7A52", BORDURE_CARTE="#E0D2AE",
        NAV_FOND="#0B1C2C", NAV_FOND2="#1F3B57", NAV_TEXTE="#F3EBD6", NAV_TEXTE2="#C9D3DF",
        NAV_ACTIF="#F3D27A", NAV_ACCENT="#C9A04A", NAV_SURVOL="#1A3550", NAV_BORD="#0B1C2C",
        NAV_SOMBRE=True, NAV_MOTIF="#C9A04A", BADGE_FOND="#C9A04A", BADGE_TEXTE="#0B1C2C",
        RECHERCHE_FOND="#183048", RECHERCHE_TEXTE="#FFFFFF",
        NAV_TEXTE_ACTIF="#0B1C2C", ENTETE_FOND="#0B1C2C", ENTETE_TEXTE="#FFFFFF", FOCUS="#C9A04A",
        LUXE=True, TITRE_SOULIGNE="#C9A04A", POLICE="IBM Plex Sans Arabic", POLICE_TITRE="El Messiri"),
    # «العصري» (طلب المدير 2026-12-03، من صور «معلقات المدير» و«التوقيت الأسبوعي» وبطاقة التلميذ):
    # خلفية رمادية زرقاء فاتحة، بطاقات بيضاء مستديرة، رأس أزرق متدرج، أزرار ملونة.
    "asri": dict(
        HERO_FOND="#0E3A73", HERO_FOND2="#1D5FAE", HERO_TEXTE="#FFFFFF", HERO_TEXTE2="#E3EEFB",
        MARINE="#0F2A4A", SARCELLE="#0F8A76", MENTHE="#7DD3FC", VIOLET="#6D3FD0", BLEU="#1E6FD9",
        ROSE="#D63655", ORANGE="#C46A0A", VERT="#1E5FB8", VERT_FONCE="#0F2A4A", VERT_CLAIR="#E4EDFA",
        ROUGE="#D63655", ROUGE_TEXTE="#A3213A", ROUGE_CLAIR="#FDECEF", PLATRE="#EEF2F8", BLANC="#FFFFFF",
        ENCRE="#0F1B2D", GRIS="#4F5D73", LIGNE="#E2E8F0", BORDURE_CHAMP="#9AA9C0", BORDURE_CARTE="#DCE3EE",
        NAV_FOND="#0E2A52", NAV_FOND2="#163E73", NAV_TEXTE="#FFFFFF", NAV_TEXTE2="#C7D6EE",
        NAV_ACTIF="#FFFFFF", NAV_ACCENT="#6CB4FF", NAV_SURVOL="#1B4682", NAV_BORD="#0E2A52",
        NAV_SOMBRE=True, NAV_MOTIF="#6CB4FF", BADGE_FOND="#2F6BC4", BADGE_TEXTE="#FFFFFF",
        RECHERCHE_FOND="#163E73", RECHERCHE_TEXTE="#FFFFFF",
        NAV_TEXTE_ACTIF="#0E2A52", ENTETE_FOND="#EEF3FA", ENTETE_TEXTE="#0F2A4A", FOCUS="#1E6FD9",
        LUXE=False, TITRE_SOULIGNE="", POLICE="IBM Plex Sans Arabic", POLICE_TITRE="IBM Plex Sans Arabic"),
}
NOMS_THEMES = {"asri": "العصري (الأزرق والبطاقات الملونة)", "layali": "الليلي والذهبي (مظهر صفحة التواصل)", "rihab": "رحاب (أزرق ماجوريل والأصفر)", "maghribi": "المغربي (الأخضر والذهبي)", "classique": "الأصلي (فاتح)", "marine": "الكحلي والذهبي",
               "violet": "البنفسجي والوردي"}
THEME_DEFAUT = "asri"   # طلب المدير 2026-12-03
# شكل أزرار التنقل أعلى الصفحات (مقترحات 2026-12-03): ornee حبوب الليلي والذهبي، segmente أزرار مقسّمة،
# cartes بطاقات ملونة، soulignes رقائق بخط سفلي، capsules كبسولات بعدّاد
STYLES_BOUTONS = {"segmente": "أزرار مقسّمة", "cartes": "بطاقات صغيرة ملونة", "soulignes": "رقائق بخط سفلي",
                  "capsules": "كبسولات بعدّاد", "ornee": "حبوب مزخرفة (الليلي والذهبي)"}
STYLE_BOUTONS_DEFAUT = "cartes"


def luminance(c: str) -> float:
    r, g, b = (int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda x: x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contraste(a: str, b: str) -> float:
    x, y = sorted((luminance(a), luminance(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


# (النص، الخلفية) المستعملة في الواجهة: يجب أن يكون التباين 4.5:1 على الأقل
PAIRES_TEXTE = (("BLANC", "VERT"), ("ENCRE", "PLATRE"), ("GRIS", "PLATRE"), ("GRIS", "BLANC"), ("ENCRE", "VERT_CLAIR"),
                ("VERT_FONCE", "VERT_CLAIR"), ("ROUGE_TEXTE", "ROUGE_CLAIR"), ("NAV_TEXTE", "NAV_FOND"),
                ("NAV_TEXTE", "NAV_FOND2"), ("NAV_TEXTE_ACTIF", "NAV_ACTIF"), ("ENTETE_TEXTE", "ENTETE_FOND"), ("NAV_ACCENT", "NAV_FOND"), ("NAV_TEXTE2", "NAV_FOND"),
                ("NAV_TEXTE2", "NAV_FOND2"), ("BADGE_TEXTE", "BADGE_FOND"), ("RECHERCHE_TEXTE", "RECHERCHE_FOND"),
                ("ENCRE", "BLANC"), ("NAV_TEXTE", "NAV_SURVOL"), ("HERO_TEXTE", "HERO_FOND"),
                ("HERO_TEXTE", "HERO_FOND2"), ("HERO_TEXTE2", "HERO_FOND"), ("HERO_TEXTE2", "HERO_FOND2"))
