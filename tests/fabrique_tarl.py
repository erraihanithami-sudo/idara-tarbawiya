"""ملف «مستويات التعلم» وهمي بنفس بنية تصدير مسار ExportNiveauxApprentissage (أسماء ورموز وهمية)."""

from pathlib import Path

import openpyxl


def classeur_niveaux(chemin: Path, classes: dict[str, list[tuple]], annee="2026/2027", niveau="الثاني ابتدائي عام",
                     attendus=("كلمة", "Mot simple", "جمع")) -> Path:
    """classes: القسم ← [(الرمز، الاسم، عربية قبلي، عربية بعدي، فرنسية قبلي، فرنسية بعدي، رياضيات قبلي، رياضيات بعدي)]"""
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for classe, eleves in classes.items():
        ws = wb.create_sheet(f"TARL-{classe}")
        ws.append(["A", "D", "E", None, "F", "H"])
        for _ in range(5):
            ws.append([])
        ws.append([None, None, "مستويات التعلم"])
        ws.append([])
        ws.append([])
        ws.append([None, "الأكاديمية", "الجهة", None, None, "المديرية الإقليمية ", "إقليم: الإقليم"])
        ws.append([])
        ws.append([None, "المؤسسة", "مدرسة تجريبية", None, None, "السنة الدراسية", annee])
        ws.append([])
        ws.append([None, "المستوى", niveau])
        ws.append([])
        ws.append([None, "TaRL المستوى المتوقع في", None, None, "اللغة العربية", "اللغة الفرنسية", "الرياضيات"])
        ws.append([None, None, None, None, *attendus])
        ws.append([])
        ws.append([None, None, None, "اللغة العربية", "اللغة العربية", "اللغة الفرنسية", "اللغة الفرنسية",
                   "الرياضيات", "الرياضيات"])
        ws.append([None, "رقم التلميذ", "الإسم الكامل", "رائز الموضعة القبلي", " رائز الموضعة البعدي",
                   "رائز الموضعة القبلي", " رائز الموضعة البعدي", "رائز الموضعة القبلي", " رائز الموضعة البعدي"])
        for e in eleves:
            ws.append([None, *e])
    wb.save(chemin)
    return chemin


def classeur_groupes(chemin: Path, classes: dict[str, tuple[str, str, str]], annee="2026/2027",
                     niveau="الرابع ابتدائي عام") -> Path:
    """تصدير «مجموعات الدعم» وهمي: القسم ← (مسار العربية، مسار الفرنسية، مسار الرياضيات)."""
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for classe, (ar, fr, ma) in classes.items():
        ws = wb.create_sheet(f"TARL-{classe}")
        ws.append(["A", "D", "E", None, "F", "H"])
        for _ in range(5):
            ws.append([])
        ws.append([None, None, "  مجموعات الدعم بتلاميذ المؤسسة"])
        ws.append([])
        ws.append([])
        ws.append([None, "الأكاديمية", "الجهة", None, None, "المديرية الإقليمية ", "إقليم: الإقليم"])
        ws.append([])
        ws.append([None, "المؤسسة", "مدرسة تجريبية", None, None, "السنة الدراسية", annee])
        ws.append([])
        ws.append([None, "المستوى", niveau])
        ws.append([None, None, None, None, None, None, "اللغة العربية", "اللغة الفرنسية", "الرياضيات"])
        ws.append([None, None, None, None, None, None, ar, fr, ma])
        ws.append([])
        ws.append([None, "رقم التلميذ", "الإسم الكامل", "النوع", "تاريخ الازدياد", "نتيجة", "اللغة العربية",
                   "اللغة الفرنسية", "الرياضيات"])
        ws.append([None, "X000000001", "أ", "ذكر", "01-01-2016", 17, "أقصوصة ", "Phrase (D.P)", "ضرب"])
    wb.save(chemin)
    return chemin


def classeur_resultats_soutien(chemin: Path, eleves: list[tuple], epreuve="رائز الموضعة القبلي", annee="2026/2027",
                               groupe="1APG-2APG-3APG") -> Path:
    """تصدير مسار «نتائج الاختبار الخاص بتلاميذ المؤسسة» وهمي (بنية Resultats_de_Soutien_des_élèves):
    eleves: (الرمز، الاسم، القسم، مستوى العربية، مستوى الفرنسية، مستوى الرياضيات، غائب) — المستوى نص من السلم أو None."""
    import datetime
    ar, fr, ma = ["مبتدئ", "حرف", "كلمة", "فقرة"], ["débutant", "lettre", "Mot simple", "Mot avancé"], \
        ["مبتدئ ", "رقم واحد", "رقمان", "جمع", "مسألة"]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "ListResultSoutien"
    ws.append(["A", "B", "C", "D", "E", "F", "G", "H"])
    for _ in range(6):
        ws.append([])
    ws.append([None, None, None, None, "  نتائج  الاختبار الخاص بتلاميذ المؤسسة"])
    ws.append([])
    ws.append([])
    ws.append([None, None, None, "الأكاديمية", "الجهة", None, None, "المديرية الإقليمية ", "إقليم: الإقليم", None, None,
               "المؤسسة", "مدرسة تجريبية"])
    ws.append([])
    ws.append([None, None, None, "المادة", 1, "10", "0000000000", *(["0011"] * 4), *(["0012"] * 4), *(["0019"] * 4),
               "0019_PLUS"])
    ws.append([None] * 7 + [11, 12, 13, 14, 1, 2, 3, 4, 20, 21, 22, 23, -1])
    ws.append([None, None, None, "السنة الدراسية", annee, None, None, "مجموعة الاختبار", groupe, None, None,
               "نوع الاختبار", epreuve])
    ws.append([])
    ws.append([])
    ws.append([None] * 7 + ["اللغة العربية", None, None, None, "اللغة الفرنسية", None, None, None, "الرياضيات",
                            None, None, None, None, "الغياب", "الأستاذ"])
    ws.append([None, None, None, "رقم التلميذ", "الإسم الكامل", "تاريخ الازدياد", "القسم", *ar, *fr, *ma])
    for code, nom, classe, a, f, m, absent in eleves:
        r = [None, None, None, code, nom, datetime.datetime(2019, 1, 1), classe]
        for echelle, v in ((ar, a), (fr, f), (ma, m)):
            r += ["X" if v is not None and e.strip() == v else None for e in echelle]
        r += ["X" if absent else None, "أستاذ تجريبي"]
        ws.append(r)
    wb.save(chemin)
    return chemin
