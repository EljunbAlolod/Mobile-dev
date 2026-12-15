r"""Generate the presenter Word guide and its flow diagrams.

Run from the repository root after installing python-docx and Pillow:
    .venv\Scripts\python.exe scripts\generate_flow_guide.py
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
SYSTEM_IMAGE = DOCS / "system-flow.png"
PROCESS_IMAGE = DOCS / "work-process-flow.png"
OUTPUT = DOCS / "student-documents-system-and-work-process-flow.docx"

NAVY = "17324D"
BLUE = "2563A6"
SKY = "DDEFFC"
TEAL = "0E7774"
TEAL_LIGHT = "D9F2EF"
AMBER = "B66A13"
AMBER_LIGHT = "FFF0D5"
GREEN = "287A4D"
GREEN_LIGHT = "E1F3E8"
RED = "A33B3B"
RED_LIGHT = "F8E2E2"
SLATE = "526475"
SLATE_LIGHT = "E8EDF2"
INK = "172333"
WHITE = "FFFFFF"


def image_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [
        Path("C:/Windows/Fonts/seguisb.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default()


def wrapped_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    lines: list[str] = []
    for paragraph in text.split("\n"):
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        current = words[0]
        for word in words[1:]:
            candidate = f"{current} {word}"
            if draw.textbbox((0, 0), candidate, font=font)[2] <= max_width:
                current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return lines


def draw_box(
    draw: ImageDraw.ImageDraw,
    bounds: tuple[int, int, int, int],
    title: str,
    detail: str,
    fill: str,
    accent: str,
    title_size: int = 29,
    detail_size: int = 23,
) -> None:
    x1, y1, x2, y2 = bounds
    draw.rounded_rectangle(bounds, radius=24, fill=f"#{fill}", outline=f"#{accent}", width=4)
    draw.rounded_rectangle((x1, y1, x1 + 14, y2), radius=7, fill=f"#{accent}")
    title_font = image_font(title_size, bold=True)
    detail_font = image_font(detail_size)
    title_lines = wrapped_lines(draw, title, title_font, x2 - x1 - 58)
    detail_lines = wrapped_lines(draw, detail, detail_font, x2 - x1 - 58)
    line_gap = 7
    title_height = len(title_lines) * (title_size + line_gap)
    detail_height = len(detail_lines) * (detail_size + line_gap)
    total_height = title_height + (13 if detail else 0) + detail_height
    cursor = y1 + max(20, (y2 - y1 - total_height) // 2)
    for line in title_lines:
        draw.text((x1 + 35, cursor), line, font=title_font, fill=f"#{INK}")
        cursor += title_size + line_gap
    if detail:
        cursor += 7
        for line in detail_lines:
            draw.text((x1 + 35, cursor), line, font=detail_font, fill=f"#{SLATE}")
            cursor += detail_size + line_gap


def draw_arrow(
    draw: ImageDraw.ImageDraw,
    start: tuple[int, int],
    end: tuple[int, int],
    color: str = BLUE,
    width: int = 7,
) -> None:
    draw.line((start, end), fill=f"#{color}", width=width)
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    length = 22
    spread = 0.55
    left = (end[0] - length * math.cos(angle - spread), end[1] - length * math.sin(angle - spread))
    right = (end[0] - length * math.cos(angle + spread), end[1] - length * math.sin(angle + spread))
    draw.polygon((end, left, right), fill=f"#{color}")


def draw_path_arrow(draw: ImageDraw.ImageDraw, points: list[tuple[int, int]], color: str = BLUE) -> None:
    for index in range(len(points) - 2):
        draw.line((points[index], points[index + 1]), fill=f"#{color}", width=7)
    draw_arrow(draw, points[-2], points[-1], color=color)


def draw_heading(draw: ImageDraw.ImageDraw, title: str, subtitle: str, width: int) -> None:
    draw.rectangle((0, 0, width, 145), fill=f"#{NAVY}")
    draw.text((62, 30), title, font=image_font(42, bold=True), fill="white")
    draw.text((64, 88), subtitle, font=image_font(23), fill="#D9E8F4")


def generate_system_flow() -> None:
    width, height = 2280, 1320
    image = Image.new("RGB", (width, height), "#F7F9FB")
    draw = ImageDraw.Draw(image)
    draw_heading(draw, "SYSTEM FLOW", "Two controlled entry paths share one transactional service and evidence store", width)

    lane_font = image_font(22, bold=True)
    for y, label, color in ((205, "MOBILE / PUBLIC API PATH", BLUE), (580, "LAPTOP / LOCAL WEB PATH", TEAL)):
        draw.rounded_rectangle((45, y - 38, 365, y + 8), radius=20, fill=f"#{color}")
        draw.text((68, y - 31), label, font=lane_font, fill="white")

    mobile = (55, 245, 350, 470)
    ngrok = (425, 245, 745, 470)
    api = (820, 245, 1190, 470)
    browser = (55, 620, 350, 845)
    local = (425, 620, 745, 845)
    web = (820, 620, 1190, 845)
    services = (1275, 405, 1695, 725)
    database = (1790, 215, 2220, 420)
    files = (1790, 500, 2220, 705)
    outputs = (1790, 785, 2220, 990)

    draw_box(draw, mobile, "Flutter Android", "Student and Records views\nJWT in secure storage", SKY, BLUE)
    draw_box(draw, ngrok, "ngrok HTTPS", "Public tunnel\n/API/v1/ only", SKY, BLUE)
    draw_box(draw, api, "API-only Django", "Waitress :8000\nDjango REST Framework", SKY, BLUE)
    draw_box(draw, browser, "Laptop browser", "Administrator and Records\nDjango session + CSRF", TEAL_LIGHT, TEAL)
    draw_box(draw, local, "Local web access", "127.0.0.1:8001\nNot exposed by ngrok", TEAL_LIGHT, TEAL)
    draw_box(draw, web, "Django web", "Records console\nAdmin and reports", TEAL_LIGHT, TEAL)
    draw_box(
        draw,
        services,
        "Shared application services",
        "Authentication and roles\nCatalog and requirements\nRequest workflow and history\nAuthorization checks",
        AMBER_LIGHT,
        AMBER,
        title_size=31,
        detail_size=24,
    )
    draw_box(draw, database, "PostgreSQL", "Requests, events, users,\ncatalog and release records", GREEN_LIGHT, GREEN)
    draw_box(draw, files, "Private attachments", "PDF/image files streamed only\nafter authorization", SLATE_LIGHT, SLATE)
    draw_box(draw, outputs, "User evidence", "Inbox notifications\nDashboard and reports\nAuditable timeline", GREEN_LIGHT, GREEN)

    draw_arrow(draw, (350, 357), (425, 357), BLUE)
    draw_arrow(draw, (745, 357), (820, 357), BLUE)
    draw_arrow(draw, (1190, 357), (1275, 485), BLUE)
    draw_arrow(draw, (350, 732), (425, 732), TEAL)
    draw_arrow(draw, (745, 732), (820, 732), TEAL)
    draw_arrow(draw, (1190, 732), (1275, 645), TEAL)
    draw_arrow(draw, (1695, 490), (1790, 318), GREEN)
    draw_arrow(draw, (1695, 565), (1790, 602), SLATE)
    draw_arrow(draw, (1695, 650), (1790, 888), GREEN)

    note_top = 1065
    draw.rounded_rectangle((55, note_top, 2220, 1260), radius=24, fill="#FFFFFF", outline="#C9D3DE", width=3)
    draw.text((85, note_top + 24), "CONTROL BOUNDARY", font=image_font(25, bold=True), fill=f"#{NAVY}")
    notes = [
        "The public tunnel rejects non-API paths; /admin/, /console/, and /api/docs/ are local only.",
        "Students read only their own requests. Records open assigned details. Administrators assign and oversee.",
        "Both interfaces call the same workflow services, so status, history, validation, and reporting stay consistent.",
    ]
    for index, note in enumerate(notes):
        y = note_top + 70 + index * 42
        draw.ellipse((88, y + 8, 102, y + 22), fill=f"#{BLUE}")
        draw.text((120, y), note, font=image_font(22), fill=f"#{INK}")

    image.save(SYSTEM_IMAGE, quality=95)


def draw_role_tag(draw: ImageDraw.ImageDraw, role: str, y: int, color: str) -> None:
    draw.rounded_rectangle((55, y, 265, y + 58), radius=23, fill=f"#{color}")
    tag_font = image_font(22, bold=True)
    box = draw.textbbox((0, 0), role, font=tag_font)
    draw.text((160 - (box[2] - box[0]) / 2, y + 14), role, font=tag_font, fill="white")


def draw_process_step(
    draw: ImageDraw.ImageDraw,
    y: int,
    role: str,
    title: str,
    detail: str,
    color: str,
    fill: str,
    height: int = 122,
) -> tuple[int, int, int, int]:
    draw_role_tag(draw, role, y + (height - 58) // 2, color)
    bounds = (330, y, 1450, y + height)
    draw_box(draw, bounds, title, detail, fill, color, title_size=27, detail_size=21)
    return bounds


def generate_process_flow() -> None:
    width, height = 2000, 2260
    image = Image.new("RGB", (width, height), "#F7F9FB")
    draw = ImageDraw.Draw(image)
    draw_heading(draw, "WORK-PROCESS FLOW", "Implemented request lifecycle, responsible role, and evidence produced at each stage", width)

    role_colors = {"STUDENT": BLUE, "ADMIN": AMBER, "RECORDS": TEAL, "SYSTEM": SLATE}
    role_fills = {"STUDENT": SKY, "ADMIN": AMBER_LIGHT, "RECORDS": TEAL_LIGHT, "SYSTEM": SLATE_LIGHT}
    steps = [
        (180, "STUDENT", "1. Prepare request", "Sign in, choose a document type, enter copies and purpose, attach and map every requirement."),
        (340, "STUDENT", "2. Submit", "DRF validates the request and creates a unique DR number, event, timestamp, and notification."),
        (500, "SYSTEM", "STATUS: SUBMITTED", "The request is persisted and is ready for administrator assignment."),
        (660, "ADMIN", "3. Review and assign", "Search the DR number, inspect the persisted details, and assign active Records personnel."),
        (820, "RECORDS", "4. Start verification", "Open the assigned request and protected attachment, then start verification."),
        (980, "SYSTEM", "STATUS: UNDER VERIFICATION", "Records checks whether all required information and files are complete."),
    ]
    boxes: list[tuple[int, int, int, int]] = []
    for y, role, title, detail in steps:
        boxes.append(draw_process_step(draw, y, role, title, detail, role_colors[role], role_fills[role]))
    for current, following in zip(boxes, boxes[1:]):
        draw_arrow(draw, ((current[0] + current[2]) // 2, current[3]), ((following[0] + following[2]) // 2, following[1]), SLATE, 6)

    decision_y = 1145
    center_x = 890
    diamond = [(center_x, decision_y), (1115, decision_y + 92), (center_x, decision_y + 184), (665, decision_y + 92)]
    draw.polygon(diamond, fill=f"#{AMBER_LIGHT}", outline=f"#{AMBER}")
    draw.line(diamond + [diamond[0]], fill=f"#{AMBER}", width=4)
    decision_font = image_font(25, bold=True)
    decision = "Requirements complete?"
    box = draw.textbbox((0, 0), decision, font=decision_font)
    draw.text((center_x - (box[2] - box[0]) / 2, decision_y + 73), decision, font=decision_font, fill=f"#{INK}")
    draw_arrow(draw, (890, 1102), (890, decision_y), SLATE, 6)

    rejected = (1530, 1148, 1940, 1325)
    draw_box(draw, rejected, "NO: REJECT", "Records enters a reason.\nSTATUS: REJECTED\nStudent sees the update.", RED_LIGHT, RED, 27, 21)
    draw_path_arrow(draw, [(1115, decision_y + 92), (1340, decision_y + 92), (1340, 1236), (1530, 1236)], RED)
    draw.text((1160, decision_y + 47), "NO", font=image_font(21, bold=True), fill=f"#{RED}")

    continuation = [
        (1375, "RECORDS", "5. Confirm completeness", "The request advances for preparation and processing."),
        (1535, "SYSTEM", "STATUS: FOR PROCESSING", "Records prepares the requested document outside or alongside the tracked workflow."),
        (1695, "RECORDS", "6. Mark ready", "Enter pickup or delivery instructions after processing is complete."),
        (1855, "SYSTEM", "STATUS: READY FOR RELEASE", "The student refreshes Requests and Inbox to see availability and instructions."),
        (2015, "RECORDS", "7. Record handover", "Enter the fake demo recipient and delivery method; the system records the release time."),
    ]
    continuation_boxes: list[tuple[int, int, int, int]] = []
    for y, role, title, detail in continuation:
        continuation_boxes.append(draw_process_step(draw, y, role, title, detail, role_colors[role], role_fills[role]))
    draw_arrow(draw, (890, decision_y + 184), (890, continuation_boxes[0][1]), GREEN, 6)
    draw.text((920, decision_y + 203), "YES", font=image_font(21, bold=True), fill=f"#{GREEN}")
    for current, following in zip(continuation_boxes, continuation_boxes[1:]):
        draw_arrow(draw, ((current[0] + current[2]) // 2, current[3]), ((following[0] + following[2]) // 2, following[1]), SLATE, 6)

    released = (1530, 2020, 1940, 2192)
    draw_box(draw, released, "STATUS: RELEASED", "Student refreshes to view the recipient, method, date, and complete timeline.", GREEN_LIGHT, GREEN, 27, 21)
    draw_arrow(draw, (1450, 2076), (1530, 2076), GREEN, 6)

    image.save(PROCESS_IMAGE, quality=95)


def set_cell_shading(cell, fill: str) -> None:
    properties = cell._tc.get_or_add_tcPr()
    shading = properties.find(qn("w:shd"))
    if shading is None:
        shading = OxmlElement("w:shd")
        properties.append(shading)
    shading.set(qn("w:fill"), fill)


def set_cell_margins(cell, top: int = 100, start: int = 120, bottom: int = 100, end: int = 120) -> None:
    properties = cell._tc.get_or_add_tcPr()
    margins = properties.first_child_found_in("w:tcMar")
    if margins is None:
        margins = OxmlElement("w:tcMar")
        properties.append(margins)
    for side, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = margins.find(qn(f"w:{side}"))
        if node is None:
            node = OxmlElement(f"w:{side}")
            margins.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def style_table(table, widths: list[float] | None = None) -> None:
    table.style = "Table Grid"
    table.autofit = False
    for row_index, row in enumerate(table.rows):
        for column_index, cell in enumerate(row.cells):
            set_cell_margins(cell)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            if widths:
                cell.width = Inches(widths[column_index])
            if row_index == 0:
                set_cell_shading(cell, NAVY)
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.font.bold = True
                        run.font.color.rgb = RGBColor(255, 255, 255)
            elif row_index % 2 == 0:
                set_cell_shading(cell, "F2F5F8")


def add_table(document: Document, headers: list[str], rows: list[list[str]], widths: list[float] | None = None):
    table = document.add_table(rows=1, cols=len(headers))
    for index, header in enumerate(headers):
        table.rows[0].cells[index].text = header
    for values in rows:
        cells = table.add_row().cells
        for index, value in enumerate(values):
            cells[index].text = value
    style_table(table, widths)
    return table


def set_repeat_table_header(row) -> None:
    properties = row._tr.get_or_add_trPr()
    repeat = OxmlElement("w:tblHeader")
    repeat.set(qn("w:val"), "true")
    properties.append(repeat)


def set_keep_with_next(paragraph) -> None:
    properties = paragraph._p.get_or_add_pPr()
    keep = OxmlElement("w:keepNext")
    properties.append(keep)


def add_page_number(paragraph) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run("STUDENT DOCUMENTS  |  ")
    run.font.size = Pt(8)
    run.font.color.rgb = RGBColor.from_string(SLATE)
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = " PAGE "
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend((begin, instruction, end))


def add_bullet(document: Document, text: str) -> None:
    paragraph = document.add_paragraph(style="List Bullet")
    paragraph.add_run(text)


def add_numbered(document: Document, lead: str, text: str) -> None:
    paragraph = document.add_paragraph(style="List Number")
    run = paragraph.add_run(lead)
    run.bold = True
    paragraph.add_run(text)


def build_document() -> None:
    document = Document()
    section = document.sections[0]
    section.top_margin = Inches(0.65)
    section.bottom_margin = Inches(0.65)
    section.left_margin = Inches(0.7)
    section.right_margin = Inches(0.7)

    styles = document.styles
    normal = styles["Normal"]
    normal.font.name = "Aptos"
    normal.font.size = Pt(9.5)
    normal.font.color.rgb = RGBColor.from_string(INK)
    normal.paragraph_format.space_after = Pt(5)
    normal.paragraph_format.line_spacing = 1.08
    for style_name, size, color in (("Title", 32, NAVY), ("Heading 1", 20, NAVY), ("Heading 2", 14, BLUE), ("Heading 3", 11, TEAL)):
        style = styles[style_name]
        style.font.name = "Aptos Display"
        style.font.size = Pt(size)
        style.font.color.rgb = RGBColor.from_string(color)
        style.font.bold = True
        style.paragraph_format.space_before = Pt(10)
        style.paragraph_format.space_after = Pt(5)
    styles["Heading 1"].paragraph_format.keep_with_next = True
    styles["Heading 2"].paragraph_format.keep_with_next = True
    styles["Heading 3"].paragraph_format.keep_with_next = True

    for current_section in document.sections:
        header = current_section.header.paragraphs[0]
        header.text = "CAPSTONE FINALS DEMONSTRATION GUIDE"
        header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        header.runs[0].font.size = Pt(8)
        header.runs[0].font.bold = True
        header.runs[0].font.color.rgb = RGBColor.from_string(BLUE)
        add_page_number(current_section.footer.paragraphs[0])

    banner = document.add_table(rows=1, cols=1)
    banner.autofit = False
    banner.cell(0, 0).width = Inches(7.0)
    banner.cell(0, 0).height = Inches(0.45)
    set_cell_shading(banner.cell(0, 0), NAVY)
    banner.cell(0, 0).text = "STUDENT DOCUMENT REQUEST, PROCESSING, AND RELEASE MANAGEMENT SYSTEM"
    banner.cell(0, 0).paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    banner.cell(0, 0).paragraphs[0].runs[0].font.color.rgb = RGBColor(255, 255, 255)
    banner.cell(0, 0).paragraphs[0].runs[0].font.bold = True
    banner.cell(0, 0).paragraphs[0].runs[0].font.size = Pt(10)

    document.add_paragraph("")
    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.style = "Title"
    title.add_run("System and\nWork-Process Flow")
    subtitle = document.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = subtitle.add_run("Presenter guide for the integrated Flutter, Django/DRF, and PostgreSQL demonstration")
    run.font.size = Pt(13)
    run.font.color.rgb = RGBColor.from_string(SLATE)

    document.add_picture(str(SYSTEM_IMAGE), width=Inches(6.75))
    document.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

    summary = document.add_table(rows=4, cols=2)
    summary_data = [
        ("Purpose", "Explain the implemented system path and demonstrate one request from submission to release."),
        ("Primary actors", "Student, administrator, and Records personnel."),
        ("Verified environment", "Flutter Android over ngrok HTTPS; local Django console/admin; PostgreSQL."),
        ("Prepared", "December 9, 2026 | Version 1.0"),
    ]
    for row_index, values in enumerate(summary_data):
        summary.rows[row_index].cells[0].text = values[0]
        summary.rows[row_index].cells[1].text = values[1]
        set_cell_shading(summary.rows[row_index].cells[0], SLATE_LIGHT)
        summary.rows[row_index].cells[0].paragraphs[0].runs[0].font.bold = True
        for cell in summary.rows[row_index].cells:
            set_cell_margins(cell)
    summary.style = "Table Grid"

    notice = document.add_paragraph()
    notice.alignment = WD_ALIGN_PARAGRAPH.CENTER
    notice.paragraph_format.space_before = Pt(12)
    run = notice.add_run("DEMO SAFEGUARD: Use only fake names, files, recipient details, and credentials. Passwords are not included in this guide.")
    run.bold = True
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor.from_string(RED)

    document.add_page_break()
    document.add_heading("1. Demonstration At A Glance", level=1)
    paragraph = document.add_paragraph()
    paragraph.add_run("Mandatory integrated transaction. ").bold = True
    paragraph.add_run(
        "Submit one new request in Flutter, send it through Django REST Framework, show the persisted transaction in Django/PostgreSQL, process it in the browser, and refresh Flutter to show the same request's final state. Keep the generated DR number visible throughout."
    )

    document.add_heading("Open These Interfaces", level=2)
    interfaces = add_table(
        document,
        ["Interface", "Address / account", "Purpose"],
        [
            ["Flutter Android", "Student: 2026-DEMO-001", "Create, track, and receive request updates."],
            ["Records console", "http://127.0.0.1:8001/console/\nrecords.demo", "Verify, process, mark ready, release, and report."],
            ["Administrator", "http://127.0.0.1:8001/console/\nadmin.demo", "Search, inspect, and assign the request."],
            ["Django admin", "http://127.0.0.1:8001/admin/\nadmin.demo", "Show users, catalog, and persisted transaction evidence."],
            ["Mobile API", "https://fernlike-trench-stegosaur.ngrok-free.dev/api/v1/", "HTTPS API built into the signed ngrok APK."],
        ],
        [1.25, 2.55, 3.25],
    )
    set_repeat_table_header(interfaces.rows[0])

    paragraph = document.add_paragraph()
    paragraph.add_run("Credentials: ").bold = True
    paragraph.add_run("Use the team's private password record and test every login before presenting. Two tabs in one browser profile share a Django session, so use separate browser profiles or sign out when changing roles.")

    document.add_heading("Preflight Checklist", level=2)
    for item in (
        "Laptop is awake, plugged in, online, and PostgreSQL is running.",
        "Local web Waitress is listening on 127.0.0.1:8001.",
        "API-only Waitress is listening on 127.0.0.1:8000.",
        "ngrok is connected to the reserved HTTPS URL; /api/v1/me/ returns JSON 401 before sign-in.",
        "The signed ngrok APK opens on the prepared OPPO phone over Wi-Fi or mobile data.",
        "The fake PDF capstone-demo-only.pdf is available in the phone's Downloads folder.",
        "Admin and Records sessions are ready in separate browser profiles.",
    ):
        add_bullet(document, f"[ ] {item}")

    document.add_heading("Recommended Demo Data", level=2)
    add_table(
        document,
        ["Field", "Fake demonstration value"],
        [
            ["Document", "Certificate of Enrollment"],
            ["Copies / purpose", "1 / Capstone demonstration"],
            ["Requirement", "Valid school ID mapped to capstone-demo-only.pdf"],
            ["Release instruction", "Collect at the demo Records counter. For demonstration only."],
            ["Recipient / method", "Demo Student / In person - demo"],
        ],
        [2.0, 5.0],
    )

    document.add_page_break()
    document.add_heading("2. System Flow", level=1)
    paragraph = document.add_paragraph(
        "The mobile and browser interfaces use separate access paths but converge on the same authorization and transactional request services. This prevents duplicated workflow logic and keeps status history, notifications, and reports consistent."
    )
    set_keep_with_next(paragraph)
    document.add_picture(str(SYSTEM_IMAGE), width=Inches(7.05))
    document.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption = document.add_paragraph("Figure 1. Implemented system and data flow.")
    caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption.runs[0].italic = True
    caption.runs[0].font.size = Pt(8)

    document.add_heading("System Sequence", level=2)
    sequence = add_table(
        document,
        ["Step", "Flow", "Result"],
        [
            ["1", "Flutter -> ngrok HTTPS -> API-only Waitress/DRF", "JWT-authenticated JSON or multipart request reaches /api/v1/."],
            ["2", "Browser -> local Waitress -> console/admin", "Session- and CSRF-protected staff action remains laptop-only."],
            ["3", "DRF or web view -> shared request services", "Role, assignment, validation, and allowed transition are checked."],
            ["4", "Services -> PostgreSQL and private attachments", "Request, event, actor, timestamp, and file metadata are persisted."],
            ["5", "Services -> notifications and report queries", "Student Inbox, dashboard totals, completion, and turnaround evidence update."],
            ["6", "Flutter refresh -> DRF -> PostgreSQL", "The student sees the same persisted status, release data, and timeline."],
        ],
        [0.55, 2.75, 3.65],
    )
    set_repeat_table_header(sequence.rows[0])

    document.add_heading("Access And Security Boundaries", level=2)
    add_bullet(document, "ngrok and the dedicated URL configuration expose only /api/v1/; public console, admin, schema, and API documentation paths return 404.")
    add_bullet(document, "Students can read their own requests; Records personnel can open assigned details; administrators assign and oversee requests.")
    add_bullet(document, "Attachments are private and stream only after an authorization check. They are not static public files.")
    add_bullet(document, "Every workflow action records the actor, time, source status, target status, and relevant release or rejection details.")

    document.add_page_break()
    document.add_heading("3. Work-Process Flow", level=1)
    paragraph = document.add_paragraph(
        "The diagram shows the exact implemented lifecycle. Rejection is allowed only while a request is Under Verification; the normal path continues through For Processing and Ready for Release before release can be recorded."
    )
    set_keep_with_next(paragraph)
    document.add_picture(str(PROCESS_IMAGE), width=Inches(5.85))
    document.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption = document.add_paragraph("Figure 2. Role-based request work process and status transitions.")
    caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption.runs[0].italic = True
    caption.runs[0].font.size = Pt(8)

    document.add_page_break()
    document.add_heading("4. Status And Responsibility Matrix", level=1)
    matrix = add_table(
        document,
        ["Current status", "Responsible role", "Action and evidence", "Next status"],
        [
            ["New request", "Student", "Select catalog item; enter request data; attach and map required fake file; submit.", "Submitted"],
            ["Submitted", "Administrator", "Find the DR number, inspect the persisted record, and assign active Records personnel.", "Submitted (assigned)"],
            ["Submitted (assigned)", "Records", "Open the protected file and select Start verification.", "Under Verification"],
            ["Under Verification", "Records", "Confirm complete with explicit confirmation, or reject with a reason.", "For Processing or Rejected"],
            ["For Processing", "Records", "Prepare the document, then enter release instructions and mark ready.", "Ready for Release"],
            ["Ready for Release", "Student", "Refresh Requests and Inbox; read release instructions.", "No change"],
            ["Ready for Release", "Records", "Hand over the document and record recipient plus delivery method.", "Released"],
            ["Released", "Student / staff", "View release date, recipient, method, full timeline, and report aggregates.", "Terminal"],
            ["Rejected", "Student / staff", "View rejection reason, actor, timestamp, and notification.", "Terminal"],
        ],
        [1.15, 1.15, 3.65, 1.25],
    )
    set_repeat_table_header(matrix.rows[0])

    document.add_heading("What The System Records", level=2)
    add_bullet(document, "A unique DR request number, document type, copies, purpose, student, and submitted timestamp.")
    add_bullet(document, "Attachment metadata and requirement mapping; file content remains in private storage.")
    add_bullet(document, "Assignment, every status event, action actor, action time, and status-specific notes.")
    add_bullet(document, "Release instructions, released timestamp, recipient, and delivery method for a completed request.")
    add_bullet(document, "Student notifications and reportable queue, volume, completion, and turnaround data.")

    document.add_heading("Role Separation", level=2)
    add_table(
        document,
        ["Role", "Permitted demonstration work", "Boundary to mention"],
        [
            ["Student", "Submit and track own requests; read own Inbox and release data.", "Cannot assign or process requests; cannot read another student's details."],
            ["Administrator", "Manage users/catalog, inspect evidence, and assign requests.", "Assignment selects an active Records account."],
            ["Records", "Open assigned details, verify, reject/process, mark ready, release, and report.", "Unassigned protected request details are not available to Records."],
        ],
        [1.15, 3.05, 3.0],
    )

    document.add_page_break()
    document.add_heading("5. Live Presenter Procedure", level=1)
    add_numbered(document, "Student submission. ", "Sign in to Flutter as 2026-DEMO-001. Choose Certificate of Enrollment, one copy, purpose Capstone demonstration, and map capstone-demo-only.pdf to Valid school ID. Submit and announce the generated DR number.")
    add_numbered(document, "Persisted evidence. ", "As admin.demo, search the same number in Request queue. Open it and show the request fields, fake PDF, Submitted status, actor, and timestamp. If asked, show the same request in Django admin.")
    add_numbered(document, "Assignment. ", "Select Assign, choose records.demo, save, and point out the assignment event.")
    add_numbered(document, "Verification. ", "As records.demo, open the assigned request and PDF. Select Start verification, then Confirm completeness and tick the explicit confirmation.")
    add_numbered(document, "Processing and readiness. ", "Select Mark ready for release and enter: Collect at the demo Records counter. For demonstration only.")
    add_numbered(document, "Student update. ", "Refresh the same request and Inbox in Flutter. Show Ready for Release, the instructions, notification, and timeline.")
    add_numbered(document, "Release. ", "As Records, select Record release and use fake recipient Demo Student and method In person - demo.")
    add_numbered(document, "Final mobile evidence. ", "Refresh Flutter. Show Released, date, recipient, delivery method, and the matching timeline.")
    add_numbered(document, "Reports. ", "Open Dashboard and Reports, choose dates covering the transaction in Asia/Manila time, group by day, and show pending totals, one completion, and turnaround hours.")

    document.add_heading("Narration Cues", level=2)
    cues = add_table(
        document,
        ["Moment", "Concise explanation"],
        [
            ["After submit", "The mobile request crossed the HTTPS API and is now a persisted PostgreSQL transaction, not a screen-only mock."],
            ["At assignment", "The administrator controls work allocation; Records processing remains assignment-scoped."],
            ["At verification", "The service enforces the next valid status and records the actor and timestamp."],
            ["At Ready", "Ready means available for pickup or delivery; it is not yet recorded as handed over."],
            ["At Released", "Recording recipient and method closes the lifecycle and supplies completion and turnaround evidence."],
        ],
        [1.4, 5.75],
    )
    set_repeat_table_header(cues.rows[0])

    document.add_heading("Optional Negative Checks", level=2)
    add_bullet(document, "Try submitting without the required file to show validation without creating a request.")
    add_bullet(document, "Before assignment, show that Records cannot open the new request's protected details.")
    add_bullet(document, "For rejection, create a separate fake request, assign it, start verification, and reject it with a fake reason. Do not reject the main release walkthrough.")

    document.add_page_break()
    document.add_heading("6. Startup And Recovery", level=1)
    document.add_paragraph("After a reboot, use three PowerShell windows from the repository root and keep them open during the demonstration.")

    document.add_heading("Window 1 - Local Web Console", level=2)
    code = "Set-Location .\\backend\n$env:DJANGO_SETTINGS_MODULE = 'config.production'\n$env:DJANGO_ALLOWED_HOSTS = '127.0.0.1'\n$env:DJANGO_USE_HTTPS = 'false'\n$env:DJANGO_CSRF_TRUSTED_ORIGINS = 'http://127.0.0.1:8001'\n& '..\\.venv\\Scripts\\waitress-serve.exe' --listen=127.0.0.1:8001 --max-request-body-size=28311552 config.wsgi:application"
    paragraph = document.add_paragraph()
    run = paragraph.add_run(code)
    run.font.name = "Cascadia Mono"
    run.font.size = Pt(8)
    set_cell = document.add_table(rows=1, cols=1)
    set_cell.cell(0, 0)._element.append(paragraph._element)
    set_cell_shading(set_cell.cell(0, 0), "F2F5F8")

    document.add_heading("Window 2 - API-only Upstream", level=2)
    code = "Set-Location .\\backend\n$env:DJANGO_SETTINGS_MODULE = 'config.ngrok'\n$env:DJANGO_ALLOWED_HOSTS = '127.0.0.1,fernlike-trench-stegosaur.ngrok-free.dev'\n$env:DJANGO_USE_HTTPS = 'true'\n& '..\\.venv\\Scripts\\waitress-serve.exe' --listen=127.0.0.1:8000 --url-scheme=https --max-request-body-size=28311552 config.wsgi:application"
    table = document.add_table(rows=1, cols=1)
    set_cell_shading(table.cell(0, 0), "F2F5F8")
    run = table.cell(0, 0).paragraphs[0].add_run(code)
    run.font.name = "Cascadia Mono"
    run.font.size = Pt(8)

    document.add_heading("Window 3 - ngrok", level=2)
    code = "curl.exe --max-time 10 --include http://127.0.0.1:8000/api/v1/me/\n& \"$env:LOCALAPPDATA\\Programs\\ngrok\\ngrok.exe\" http http://127.0.0.1:8000 `\n  --url=https://fernlike-trench-stegosaur.ngrok-free.dev `\n  --inspect=false --traffic-policy-file '.\\scripts\\ngrok-api-policy.yml'"
    table = document.add_table(rows=1, cols=1)
    set_cell_shading(table.cell(0, 0), "F2F5F8")
    run = table.cell(0, 0).paragraphs[0].add_run(code)
    run.font.name = "Cascadia Mono"
    run.font.size = Pt(8)

    paragraph = document.add_paragraph()
    paragraph.add_run("Expected probe: ").bold = True
    paragraph.add_run("JSON 401 means the API is online and requires authentication. Public 404 responses for /console/, /admin/, and /api/docs/ are expected.")

    document.add_heading("Troubleshooting", level=2)
    add_table(
        document,
        ["Symptom", "Check"],
        [
            ["Phone cannot connect", "Confirm laptop internet, API Waitress, ngrok, reserved URL, and phone data/Wi-Fi. Probe /api/v1/me/."],
            ["Web console unavailable", "Confirm PostgreSQL and local Waitress on 127.0.0.1:8001. Do not use the ngrok URL for console/admin."],
            ["Login fails", "Verify the username and private password record. Reset only through an authorized administrator."],
            ["Upload rejected", "Use PDF/JPG/PNG under the configured limit and map the file to the named requirement."],
            ["Records access denied", "Confirm the request is assigned to the signed-in Records user."],
            ["Action unavailable", "Check the current status. The system exposes only the action allowed from that status."],
            ["Report appears empty", "Use From/To dates that include the submission and release in Asia/Manila time."],
        ],
        [1.7, 5.35],
    )

    document.add_heading("Evidence To Capture", level=2)
    for item in (
        "Generated DR number and Submitted screen in Flutter.",
        "Web request detail with assignment and persisted attachment mapping.",
        "Web timeline showing every status, actor, and timestamp.",
        "Final Released state and Inbox notification in Flutter.",
        "Report date range, completion count, and turnaround result.",
        "Device, HTTPS URL, APK version/hash, date/time, and expected versus observed result in the acceptance register.",
    ):
        add_bullet(document, f"[ ] {item}")

    document.add_paragraph("")
    closing = document.add_table(rows=1, cols=1)
    set_cell_shading(closing.cell(0, 0), NAVY)
    closing.cell(0, 0).text = "Scope boundary: The application manages document requests, processing evidence, and release records. It does not create or alter official academic records. Catalog content requires Records Office approval before operational adoption."
    closing.cell(0, 0).paragraphs[0].runs[0].font.color.rgb = RGBColor(255, 255, 255)
    closing.cell(0, 0).paragraphs[0].runs[0].font.bold = True
    set_cell_margins(closing.cell(0, 0), 180, 180, 180, 180)

    core_properties = document.core_properties
    core_properties.title = "Student Documents System and Work-Process Flow"
    core_properties.subject = "Capstone finals system flow, workflow, and presenter procedure"
    core_properties.author = "Student Documents Project Team"
    core_properties.keywords = "Flutter, Django, DRF, PostgreSQL, system flow, workflow, capstone"
    document.save(OUTPUT)


if __name__ == "__main__":
    generate_system_flow()
    generate_process_flow()
    build_document()
    print(f"Generated {SYSTEM_IMAGE.relative_to(ROOT)}")
    print(f"Generated {PROCESS_IMAGE.relative_to(ROOT)}")
    print(f"Generated {OUTPUT.relative_to(ROOT)}")
