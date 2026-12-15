r"""Generate the short adviser demo guide (Word).

Run from the repository root:
    .venv\Scripts\python.exe scripts\generate_adviser_guide.py
"""

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "student-documents-adviser-demo-guide.docx"
BASE_URL = "https://mobile-dev-iota.vercel.app"
DEMO_PASSWORD = "passworddemo2026"


def shade(cell, fill: str) -> None:
    props = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill)
    props.append(shading)


def main() -> None:
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.6)
    section.bottom_margin = Inches(0.6)
    section.left_margin = Inches(0.7)
    section.right_margin = Inches(0.7)

    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    for name, size in (("Heading 1", 16), ("Heading 2", 12)):
        style = doc.styles[name]
        style.font.name = "Calibri"
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor(0x17, 0x32, 0x4D)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("Student Documents — Adviser Demo Guide")
    run.bold = True
    run.font.size = Pt(20)
    run.font.color.rgb = RGBColor(0x17, 0x32, 0x4D)

    intro = doc.add_paragraph()
    intro.alignment = WD_ALIGN_PARAGRAPH.CENTER
    intro.add_run(
        "Short guide for the live capstone demonstration. "
        "All names, files, and accounts below are fake demo data."
    ).italic = True

    doc.add_heading("1. Install the Android app", level=1)
    steps = [
        "Open the web console login page in the phone browser: " + BASE_URL + "/console/login/",
        "Tap “Download Android App (.apk)” under the sign-in form (the same page also has this guide).",
        "When prompted, allow installs from the browser (Settings → Install unknown apps → allow this browser), then open the downloaded APK and tap Install.",
        "Open “Student Documents” and sign in as demo.student.",
    ]
    for step in steps:
        doc.add_paragraph(step, style="List Number")

    doc.add_heading("2. Demo accounts (temporary password)", level=1)
    table = doc.add_table(rows=1, cols=3)
    table.style = "Table Grid"
    for idx, header in enumerate(["Account", "Password", "Used for"]):
        cell = table.rows[0].cells[idx]
        cell.text = header
        shade(cell, "17324D")
        for paragraph in cell.paragraphs:
            for run in paragraph.runs:
                run.font.color.rgb = RGBColor(255, 255, 255)
                run.bold = True
    rows = [
        ("demo.student", DEMO_PASSWORD, "Flutter app: submit and track requests, read Inbox"),
        ("demo.records", DEMO_PASSWORD, "Web console: verify, ready-for-release, record release"),
        ("demo.admin", DEMO_PASSWORD, "Web console: assign requests; Django admin oversight"),
    ]
    for values in rows:
        cells = table.add_row().cells
        for idx, value in enumerate(values):
            cells[idx].text = value
    doc.add_paragraph(
        "All demo accounts share one temporary dummy password for presentation speed. "
        "Change or disable these accounts after the demo."
    )

    doc.add_heading("3. Live demo (about 3 minutes)", level=1)
    demo_steps = [
        "Flutter (demo.student): New request → Certificate of Enrollment → 1 copy → purpose “Capstone demonstration” → attach the demo PDF and map it to Valid school ID → Submit. Note the DR number.",
        "Web console (demo.admin): open the request by its DR number → Assign → demo.records.",
        "Web console (demo.records): open the request and PDF → Start verification → Confirm completeness → Mark ready for release (“Collect at the demo Records counter. For demonstration only.”).",
        "Flutter (demo.student): refresh the request and Inbox → Ready for Release with instructions.",
        "Web console (demo.records): Record release (Demo Student / In person - demo). Refresh Flutter → Released. Open Dashboard/Reports to show the completed counts.",
    ]
    for step in demo_steps:
        doc.add_paragraph(step, style="List Number")

    doc.add_heading("4. Links", level=1)
    for label, url in [
        ("Records console", BASE_URL + "/console/"),
        ("Django admin", BASE_URL + "/admin/"),
        ("API docs (Swagger)", BASE_URL + "/api/docs/"),
        ("System health check", BASE_URL + "/health/"),
    ]:
        p = doc.add_paragraph(style="List Bullet")
        p.add_run(label + ": ").bold = True
        p.add_run(url)

    doc.add_paragraph(
        "The system manages document requests, processing evidence, and release records. "
        "It does not create or alter official academic records."
    )

    doc.core_properties.title = "Student Documents — Adviser Demo Guide"
    doc.core_properties.subject = "Short adviser guide: install, demo accounts, and live demo steps"
    doc.core_properties.author = "Student Documents Project Team"
    doc.save(OUTPUT)
    print(f"Generated {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
