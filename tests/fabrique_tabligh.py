"""ملف Excel وهمي بنفس بنية تصدير الموظفين من منصة «تبليغ» (AGENT_xxxx.xlsx). أسماء وأرقام وهمية."""

from pathlib import Path

import openpyxl

COLONNES = ["COD_AG", "CIN", "NOM_AR", "NOM_FR", "PRENOM_AR", "PRENOM_FR", "SEX", "SIT_FAM", "DATE_SIT_FAM", "CODE_NAT",
            "DATE_NAISSANCE", "ANNEE_NAISS", "DATE_NAISS_RETRAITE", "DATE_DECES", "CD_ETAB", "LIBELLE_FR_AFF",
            "LIBELLE_AR_AFF", "DATE_DEBUT_AFF", "DATE_FIN_AFF", "ADRESSE_FR", "ADRESSE_AR", "PPR_NUM", "T_AGT", "RIB",
            "CD_DISCIPLINE", "LL_DISCIP", "CD_CYCLE", "LL_CYCLE", "EMAIL", "TEL"]

# (رقم التأجير، البطاقة، النسب ع، الاسم ع، النسب ف، الاسم ف، النوع، مؤسسة التعيين، التخصص، رمز التخصص، السلك)
AGENTS = [
    ("8800001", "TB880001", "التجريبي", "سعيد", "ETTAJRIBI", "SAID", "M", "الوحدة المركزية", "FRANCAIS", "0012", "10"),
    # النسب والاسم بالعربية مقلوبان كما يرد في بعض أسطر تبليغ
    ("8800002", "TB880002", "كريمة", "المثالي", "EL MITHALI", "KARIMA", "F", "وحدة فرعية", "ARABE", "0011", "10"),
    # الاسم الكامل في خانة النسب والاسم فارغ
    ("8800003", "TB880003", "نادية الوهمي", " ", "EL OUAHMI", "NADIA", "F", "الوحدة المركزية", "AMAZIGHIA", "0017", "10"),
    ("8800004", "TB880004", "المدير", "أحمد", "EL MOUDIR", "AHMED", "M", "الوحدة المركزية",
     "SCIENCE ET TECHNIQUE ADMINISTRATIVE", "0322", "10"),
]


def classeur_tabligh(chemin: Path, agents=AGENTS) -> Path:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "agent"
    ws.append(COLONNES)
    for ppr, cin, nar, par, nfr, pfr, sexe, aff, ll, cd, cyc in agents:
        v = {"COD_AG": ppr, "CIN": cin, "NOM_AR": nar, "PRENOM_AR": par, "NOM_FR": nfr, "PRENOM_FR": pfr, "SEX": sexe,
             "SIT_FAM": "M", "CODE_NAT": "MA", "DATE_NAISSANCE": "1985-03-04 00:00:00", "CD_ETAB": "00000X",
             "LIBELLE_AR_AFF": aff, "DATE_DEBUT_AFF": "2019-09-02 00:00:00", "DATE_FIN_AFF": "2100-01-01 00:00:00",
             "ADRESSE_FR": "HAY TAJRIBI N 1", "PPR_NUM": ppr, "T_AGT": "AREF", "RIB": "000000000000000000000000",
             "CD_DISCIPLINE": cd, "LL_DISCIP": ll, "CD_CYCLE": cyc, "LL_CYCLE": "PRIMAIRE", "TEL": "0600000000"}
        ws.append([v.get(c) for c in COLONNES])
    wb.save(chemin)
    return chemin
