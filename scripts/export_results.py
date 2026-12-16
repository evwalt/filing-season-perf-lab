"""Export the measured evidence and decision summary to Office formats."""
import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from docx import Document
from docx.shared import Inches as WordInches, Pt as WordPt, RGBColor as WordColor
from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1] / "docs" / "results"
NAVY = "183044"
TEAL = "00747A"
GRAY = "456171"
PALE = "EDF5F6"


def table_data(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def clean_text(line):
    line = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", line)
    return line.replace("**", "").replace("`", "")


def export_word():
    document = Document()
    document.core_properties.author = "Filing season performance lab"
    document.core_properties.title = "Filing peak performance results"
    document.core_properties.last_modified_by = "Filing season performance lab"
    document.core_properties.created = document.core_properties.modified = datetime.now(timezone.utc).replace(tzinfo=None)
    section = document.sections[0]
    section.top_margin = WordInches(.7)
    section.bottom_margin = WordInches(.65)
    for style_name in ("Title", "Heading 1", "Heading 2", "Normal"):
        style = document.styles[style_name]
        style.font.name = "Arial"
        style.font.color.rgb = WordColor.from_string("000000" if style_name == "Title" else NAVY)
    document.styles["Normal"].font.size = WordPt(10.5)

    table = None
    for raw in (ROOT / "report.md").read_text().splitlines():
        if not raw:
            table = None
            continue
        if raw.startswith("|"):
            values = [clean_text(value.strip()) for value in raw.strip("|").split("|")]
            if all(re.fullmatch(r"[: -]+", value) for value in values):
                continue
            if table is None:
                table = document.add_table(rows=0, cols=len(values))
                table.style = "Light Shading Accent 1"
            for cell, value in zip(table.add_row().cells, values):
                cell.text = value
            continue
        line = clean_text(raw)
        if line.startswith("# "):
            document.add_heading(line[2:], 0)
        elif line.startswith("## "):
            document.add_heading(line[3:], 1)
        elif line.startswith("### "):
            document.add_heading(line[4:], 2)
        elif line.startswith("- "):
            document.add_paragraph(line[2:], style="List Bullet")
        else:
            document.add_paragraph(line)
    document.save(ROOT / "report.docx")


def cell_value(value):
    if not value:
        return None
    if value in {"True", "False"}:
        return value == "True"
    try:
        return int(value)
    except ValueError:
        try:
            return float(value)
        except ValueError:
            return value


def worksheet(wb, title, rows):
    sheet = wb.create_sheet(title)
    keys = list(rows[0])
    for row in [keys, *[[cell_value(values.get(key)) for key in keys] for values in rows]]:
        sheet.append(row)
    for cell in sheet[1]:
        cell.value = cell.value.replace("_", " ").capitalize()
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=NAVY)
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    sheet.row_dimensions[1].height = 32
    for column in sheet.columns:
        for cell in column[1:]:
            if isinstance(cell.value, float):
                cell.number_format = "0.00"
        width = max(len(str(column[0].value)) * .68 + 3, 16)
        sheet.column_dimensions[get_column_letter(column[0].column)].width = min(width, 30)
    sheet.column_dimensions["A"].width = 24
    sheet.freeze_panes = "B2"
    sheet.auto_filter.ref = sheet.dimensions
    return sheet


def export_workbook(runs, stages):
    workbook = Workbook()
    workbook.remove(workbook.active)
    workbook.properties.creator = "Filing season performance lab"
    worksheet(workbook, "Runs", runs)
    worksheet(workbook, "Stages", stages)
    series = [row for row in stages if row["run"] == "wal-step"]
    if series:
        curve = worksheet(workbook, "Scalability", [
            {key: row[key] for key in ("offered_rps", "p95_ms", "completed_per_scheduled_second", "dropped")}
            for row in series
        ])
        chart = LineChart()
        chart.title = "Response time as filing traffic rises"
        chart.y_axis.title = "p95 response time (ms)"
        chart.x_axis.title = "Offered requests per second"
        chart.add_data(Reference(curve, min_col=2, min_row=1, max_row=curve.max_row), titles_from_data=True)
        chart.set_categories(Reference(curve, min_col=1, min_row=2, max_row=curve.max_row))
        chart.legend = None
        chart.width = 21
        chart.height = 11
        curve.add_chart(chart, "A10")
    mobile = []
    for label in ("baseline", "loaded"):
        path = ROOT / f"mobile-{label}.json"
        if path.is_file():
            mobile.extend({"condition": label, **sample} for sample in json.loads(path.read_text())["samples"])
    if mobile:
        worksheet(workbook, "Mobile timing", mobile)
    workbook.save(ROOT / "run-data.xlsx")


def add_text(slide, text, x, y, width, height, size, color=NAVY, bold=False):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(width), Inches(height))
    frame = box.text_frame
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = Inches(0)
    frame.margin_top = frame.margin_bottom = Inches(0)
    for i, line in enumerate(text.split("\n")):
        paragraph = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        paragraph.text = line
        paragraph.font.name = "Arial"
        paragraph.font.size = Pt(size)
        paragraph.font.color.rgb = RGBColor.from_string(color)
        paragraph.font.bold = bold
        paragraph.space_after = Pt(14)
    return box


def slide_header(deck, title):
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = RGBColor.from_string("FFFFFF")
    add_text(slide, title, .8, .72, 11.75, 1, 33, bold=True)
    return slide


def metric(slide, value, label, x, width=3.85):
    add_text(slide, value, x, 2.02, width, .95, 44, TEAL, True)
    add_text(slide, label, x, 3.0, width, 1.1, 17, GRAY)


def export_slides(runs):
    by_name = {row["run"]: row for row in runs}
    load = by_name["wal-load"]
    before = by_name["paired-delete-960"]
    after = by_name["paired-wal-960"]
    deck = Presentation()
    deck.slide_width = Inches(13.333)
    deck.slide_height = Inches(7.5)
    deck.core_properties.author = "Filing season performance lab"
    deck.core_properties.title = "Filing peak performance results"
    deck.core_properties.last_modified_by = "Filing season performance lab"
    deck.core_properties.created = deck.core_properties.modified = datetime.now(timezone.utc).replace(tzinfo=None)

    slide = slide_header(deck, "Filing peak at 120 requests per second")
    metric(slide, f'{float(load["p95_ms"]):.1f} ms', "95th-percentile response time\n250 ms target", .8)
    metric(slide, f'{float(load["completed_rps"]):.1f}', "Completed requests per second\n120 offered per second", 4.85)
    metric(slide, load["acknowledged"], "Accepted filings verified\nNo receipt mismatches", 8.9, 3.6)
    add_text(slide, "45-second workload with 35% new filings and 65% status queries. "
             "Single Intel Core i5 host, loopback HTTP, and SQLite.", .8, 5.35, 11.5, 1.05, 19, GRAY)

    slide = slide_header(deck, "Write-ahead logging under overload")
    metric(slide, f'{float(before["p95_ms"]):.1f} ms', "Rollback journal p95", .8)
    metric(slide, f'{float(after["p95_ms"]):.1f} ms', "Write-ahead logging p95", 4.85)
    metric(slide, f'{before["sqlite_lock_timeouts"]} to {after["sqlite_lock_timeouts"]}', "SQLite lock timeouts", 8.9, 3.6)
    add_text(slide, "Matched 25-second probes at 960 offered requests per second. "
             "Each probe started with a fresh database and used the same workload.", .8, 5.35, 11.5, 1.1, 19, GRAY)

    slide = slide_header(deck, "Before adopting a capacity target")
    add_text(slide, "Performance testing", .8, 1.95, 3.2, .6, 20, TEAL, True)
    add_text(slide, "Repeat the saturation test with the generator on a separate host.", 4.2, 1.95, 8.1, .9, 21)
    add_text(slide, "Environment support", .8, 3.23, 3.2, .6, 20, TEAL, True)
    add_text(slide, "Extend the soak and observe thread queues, memory, and disk behavior.", 4.2, 3.23, 8.1, .9, 21)
    add_text(slide, "Business analysis", .8, 4.51, 3.2, .6, 20, TEAL, True)
    add_text(slide, "Validate the filing spike and read/write mix against observed traffic.", 4.2, 4.51, 8.1, .9, 21)
    deck.save(ROOT / "summary.pptx")


if __name__ == "__main__":
    runs = table_data(ROOT / "runs.csv")
    stages = table_data(ROOT / "stages.csv")
    export_word()
    export_workbook(runs, stages)
    export_slides(runs)
