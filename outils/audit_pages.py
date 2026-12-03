"""تدقيق عدد صفحات مخرجات البرنامج (طلب المدير 2026-12-03).

تُشغَّل الاختبارات (بيانات وهمية) مع IDARA_AUDIT_DOCS، فتُنسخ كل وثيقة Word مولَّدة إلى ذلك المجلد. هذه الأداة
تحوّلها إلى PDF بـ LibreOffice على Windows (حيث خط Sakkal Majalla موجود كما عند المستعملين)، وتكتب لكل وثيقة
عدد صفحاتها ونسبة امتلاء صفحتها الأخيرة، فتظهر الوثائق التي تنتقل أسطرها الأخيرة إلى صفحة ثانية.
الاستعمال: python outils/audit_pages.py <مجلد الوثائق> <ملف التقرير>
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path


def soffice() -> str:
    for c in ("soffice", r"C:\Program Files\LibreOffice\program\soffice.exe"):
        if shutil.which(c) or Path(c).exists():
            return c
    raise SystemExit("LibreOffice غير موجود")


def pages_pdf(pdf: Path) -> list[int]:
    """عدد الحروف في كل صفحة (تقريباً) لتقدير امتلاء الصفحة الأخيرة."""
    try:
        from pypdf import PdfReader
        r = PdfReader(str(pdf))
        return [len((p.extract_text() or "").strip()) for p in r.pages]
    except ImportError:
        n = len(re.findall(rb"/Type\s*/Page[^s]", pdf.read_bytes()))
        return [0] * n


def main(rep: Path, rapport: Path) -> None:
    docs = sorted(rep.glob("*.docx"))
    out = rep / "pdf"
    out.mkdir(exist_ok=True)
    so = soffice()
    for i in range(0, len(docs), 25):
        subprocess.run([so, "--headless", "--convert-to", "pdf", "--outdir", str(out),
                        *map(str, docs[i:i + 25])], check=False, timeout=900)
    lignes = ["pages\tderniere/premiere\tdocument"]
    for d in docs:
        pdf = out / (d.stem + ".pdf")
        if not pdf.exists():
            lignes.append(f"?\t\t{d.name}")
            continue
        p = pages_pdf(pdf)
        ratio = f"{p[-1] / max(1, p[0]):.2f}" if len(p) > 1 else ""
        lignes.append(f"{len(p)}\t{ratio}\t{d.name}")
    rapport.write_text("\n".join(lignes), encoding="utf-8")
    print("\n".join(lignes))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
