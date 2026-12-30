"""Builds the PDF test report from the data collected by utils.reporting."""
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from utils.reporting import RunRecorder

BRAND = colors.HexColor("#42000a")
PASS = colors.HexColor("#1e8e3e")
FAIL = colors.HexColor("#d93025")
SKIP = colors.HexColor("#b06000")
GRID = colors.HexColor("#d0d0d0")
HEADER_BG = colors.HexColor("#f2e6e7")
LIGHT_ROW = colors.HexColor("#fafafa")

NOT_RUN = colors.HexColor("#757575")

STATUS_COLOURS = {"PASSED": PASS, "FAILED": FAIL, "SKIPPED": SKIP, "NOT EXECUTED": NOT_RUN}
CASE_LABELS = ("Total", "Passed", "Failed", "Not Executed")
CASE_FILLS = (BRAND, PASS, FAIL, NOT_RUN)
MODULE_ORDER = ["Device Setup", "Merchant Portal", "Admin Portal", "Mobile App", "General"]


def _pass_rate(counts: dict) -> str:
    return f"{counts['Passed'] * 100 / counts['Total']:.1f}%" if counts["Total"] else "-"

PAGE_WIDTH = A4[0] - 30 * mm  # usable width with 15 mm margins

_styles = getSampleStyleSheet()
TITLE = ParagraphStyle("Title", parent=_styles["Title"], textColor=BRAND, fontSize=22, spaceAfter=4)
SUBTITLE = ParagraphStyle("Sub", parent=_styles["Normal"], alignment=1, textColor=colors.grey, fontSize=10)
H2 = ParagraphStyle("H2", parent=_styles["Heading2"], textColor=BRAND, spaceBefore=10, spaceAfter=6)
H3 = ParagraphStyle("H3", parent=_styles["Heading3"], textColor=BRAND, spaceBefore=8, spaceAfter=4)
BODY = ParagraphStyle("Body", parent=_styles["Normal"], fontSize=9, leading=12)
CELL = ParagraphStyle("Cell", parent=BODY, fontSize=8.5, leading=11)
CELL_BOLD = ParagraphStyle("CellBold", parent=CELL, fontName="Helvetica-Bold")
CAPTION = ParagraphStyle("Caption", parent=BODY, fontName="Helvetica-Bold", textColor=BRAND, spaceBefore=6)
ERROR = ParagraphStyle("Error", parent=CELL, fontName="Courier", fontSize=7.5, leading=9.5, textColor=FAIL)


def _p(text, style=CELL) -> Paragraph:
    return Paragraph(escape(str(text)).replace("\n", "<br/>"), style)


def _status(status: str) -> Paragraph:
    colour = STATUS_COLOURS.get(status, colors.grey).hexval()[2:]
    return Paragraph(f'<font color="#{colour}"><b>{escape(status)}</b></font>', CELL)


def _table(rows, col_widths, header=True) -> Table:
    table = Table(rows, colWidths=col_widths, repeatRows=1 if header else 0)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.5, GRID),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), HEADER_BG)]
        style += [("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_ROW])]
    table.setStyle(TableStyle(style))
    return table


def _key_value_table(pairs) -> Table:
    rows = [[_p(k, CELL_BOLD), v if isinstance(v, Paragraph) else _p(v)] for k, v in pairs]
    table = _table(rows, [45 * mm, PAGE_WIDTH - 45 * mm], header=False)
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, -1), HEADER_BG)]))
    return table


def _format_duration(seconds: float) -> str:
    minutes, secs = divmod(int(round(seconds)), 60)
    return f"{minutes}m {secs}s" if minutes else f"{seconds:.1f}s"


def _counts_banner(counts: dict, labels=("Total", "Passed", "Failed", "Skipped"),
                   fills=(BRAND, PASS, FAIL, SKIP), names=None) -> Table:
    names = names or labels
    big = ParagraphStyle("Big", parent=BODY, alignment=1, textColor=colors.white, fontSize=18, leading=22,
                         fontName="Helvetica-Bold")
    small = ParagraphStyle("Small", parent=BODY, alignment=1, textColor=colors.white, fontSize=9)
    row = [[Paragraph(str(counts[label]), big), Paragraph(name, small)] for label, name in zip(labels, names)]
    table = Table([row], colWidths=[PAGE_WIDTH / len(labels)] * len(labels))
    style = [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 8),
             ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]
    for i, fill in enumerate(fills):
        style.append(("BACKGROUND", (i, 0), (i, 0), fill))
    table.setStyle(TableStyle(style))
    return table


def _screenshot(caption: str, path: str):
    if not Path(path).exists():
        return _p(f"{caption} (screenshot missing)")
    width_px, height_px = ImageReader(path).getSize()
    width = PAGE_WIDTH
    height = width * height_px / width_px
    max_height = 150 * mm  # portrait phone screenshots must fit on a page with their caption
    if height > max_height:
        width, height = width * max_height / height, max_height
    return KeepTogether([Paragraph(escape(caption), CAPTION), Spacer(1, 2), Image(path, width, height)])


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.grey)
    canvas.drawString(15 * mm, 10 * mm, "QWQER Automation Test Report")
    canvas.drawRightString(A4[0] - 15 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


def build_pdf_report(run: RunRecorder, run_info: dict) -> Path:
    run.pdf_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(run.pdf_path), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
        topMargin=15 * mm, bottomMargin=18 * mm, title="QWQER Automation Test Report",
    )
    counts = run.counts()
    if counts["Failed"]:
        overall = "FAILED"
    elif counts["Passed"]:
        overall = "PASSED"
    else:
        overall = "SKIPPED"
    finished = run.finished or datetime.now()

    story = [
        Paragraph("QWQER Automation Test Report", TITLE),
        Paragraph(f"Generated {finished.strftime('%d %b %Y, %I:%M %p')}", SUBTITLE),
        Spacer(1, 10),
    ]

    # ---- Overall result
    banner = Table([[Paragraph(f'<font color="white"><b>OVERALL RESULT: {overall}</b></font>',
                               ParagraphStyle("Banner", parent=BODY, fontSize=13, alignment=1))]],
                   colWidths=[PAGE_WIDTH])
    banner.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), STATUS_COLOURS[overall]),
                                ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    case_counts = run.case_counts()
    story += [banner, Spacer(1, 8),
              Paragraph(f"Test Cases (every step is one test case) - pass rate {_pass_rate(case_counts)}", H3),
              _counts_banner(case_counts, CASE_LABELS, CASE_FILLS,
                             ("Total Test Cases", "Passed", "Failed", "Not Executed"))]

    # TC ids are numbered across the whole run
    tc_ids, n = {}, 0
    for result in run.results:
        for case in result.cases:
            n += 1
            tc_ids[id(case)] = f"TC-{n:03d}"

    # ---- Failure impact
    for result in run.results:
        failed = [c for c in result.cases if c.status == "FAILED"]
        if failed:
            blocked = sum(1 for c in result.cases if c.status == "NOT EXECUTED")
            case = failed[0]
            text = (f"<b>{escape(result.name)}</b> failed at <b>{tc_ids[id(case)]}</b> "
                    f"({escape(case.module)}): {escape(case.title)}.<br/>"
                    f"Reason: {escape(case.remark or '-')}<br/>"
                    f"<b>{blocked}</b> later test case(s) could not run because of this failure.")
            box = Table([[Paragraph(text, CELL)]], colWidths=[PAGE_WIDTH])
            box.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1, FAIL),
                                     ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fdecea"))]))
            story += [Paragraph("Failure Impact", H2), box]

    # ---- Run information
    story.append(Paragraph("Run Information", H2))
    info = [
        ("Start time", run.started.strftime("%d %b %Y, %I:%M:%S %p")),
        ("End time", finished.strftime("%d %b %Y, %I:%M:%S %p")),
        ("Total duration", _format_duration((finished - run.started).total_seconds())),
        ("Test scenarios", f"{counts['Total']} (passed {counts['Passed']}, failed {counts['Failed']}, "
                           f"skipped {counts['Skipped']})"),
        *run_info.items(),
    ]
    story.append(_key_value_table(info))

    # ---- Module-wise result
    modules = {}
    for result in run.results:
        for case in result.cases:
            row = modules.setdefault(case.module, {"Total": 0, "Passed": 0, "Failed": 0, "Not Executed": 0})
            row["Total"] += 1
            key = {"PASSED": "Passed", "FAILED": "Failed"}.get(case.status, "Not Executed")
            row[key] += 1
    if modules:
        story.append(Paragraph("Result by Module", H2))
        rows = [[_p(h, CELL_BOLD) for h in ("Module", "Test Cases", "Passed", "Failed", "Not Executed", "Pass Rate")]]
        ordered = sorted(modules, key=lambda m: MODULE_ORDER.index(m) if m in MODULE_ORDER else 99)
        for module in ordered + ["__total__"]:
            c = case_counts if module == "__total__" else modules[module]
            style = CELL_BOLD if module == "__total__" else CELL
            rows.append([_p("Total" if module == "__total__" else module, style), _p(c["Total"], style),
                         _p(c["Passed"], style), _p(c["Failed"], style), _p(c["Not Executed"], style),
                         _p(_pass_rate(c), style)])
        w = (PAGE_WIDTH - 50 * mm) / 5
        story.append(_table(rows, [50 * mm] + [w] * 5))

    # ---- Scenario summary
    story.append(Paragraph("Test Scenario Summary", H2))
    rows = [[_p(h, CELL_BOLD) for h in ("No.", "Scenario", "Test Cases", "Passed", "Failed", "Not Exec.",
                                        "Status", "Duration")]]
    for i, result in enumerate(run.results, start=1):
        c = result.case_counts()
        rows.append([_p(i), _p(result.name), _p(c["Total"]), _p(c["Passed"]), _p(c["Failed"]),
                     _p(c["Not Executed"]), _status(result.status), _p(_format_duration(result.duration))])
    fixed = [10 * mm, 16 * mm, 16 * mm, 14 * mm, 16 * mm, 22 * mm, 18 * mm]
    story.append(_table(rows, [fixed[0], PAGE_WIDTH - sum(fixed)] + fixed[1:]))

    # ---- Details per scenario
    for i, result in enumerate(run.results, start=1):
        story += [PageBreak(), Paragraph(f"Scenario {i}: {escape(result.name)}", H2)]
        c = result.case_counts()
        details = [("Status", _status(result.status)), ("Duration", _format_duration(result.duration)),
                   ("Test cases", f"{c['Total']} total - {c['Passed']} passed, {c['Failed']} failed, "
                                  f"{c['Not Executed']} not executed (pass rate {_pass_rate(c)})")]
        if result.description:
            details.insert(0, ("Description", result.description))
        story.append(_key_value_table(details))

        if result.data:
            story += [Paragraph("Test Data / Results", H3), _key_value_table(result.data.items())]

        if result.error:
            story += [Paragraph("Skip Reason" if result.status == "SKIPPED" else "Failure Reason", H3)]
            # kept to what fits on one page (a table cell cannot be split across pages)
            lines = result.error[:2500].splitlines()
            error_text = "\n".join(lines[:45]) + ("\n..." if len(lines) > 45 else "")
            error_box = Table([[_p(error_text, ERROR)]], colWidths=[PAGE_WIDTH])
            error_box.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1, FAIL),
                                           ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fdecea"))]))
            story.append(error_box)

        if result.cases:
            story.append(Paragraph("Test Cases", H3))
            rows = [[_p(h, CELL_BOLD) for h in ("TC ID", "Module", "Test Case", "Time", "Result")]]
            highlight = []
            for row_no, case in enumerate(result.cases, start=1):
                text = escape(case.title)
                if case.remark:
                    text += f'<br/><font color="#{FAIL.hexval()[2:]}" size="7.5">{escape(case.remark[:300])}</font>'
                rows.append([_p(tc_ids[id(case)]), _p(case.module), Paragraph(text, CELL), _p(case.time),
                             _status(case.status)])
                if case.status == "FAILED":
                    highlight.append(("BACKGROUND", (0, row_no), (-1, row_no), colors.HexColor("#fdecea")))
                elif case.status == "NOT EXECUTED":
                    highlight.append(("TEXTCOLOR", (0, row_no), (-1, row_no), NOT_RUN))
            table = _table(rows, [17 * mm, 25 * mm, PAGE_WIDTH - 84 * mm, 16 * mm, 26 * mm])
            if highlight:
                table.setStyle(TableStyle(highlight))
            story.append(table)

        if result.screenshots:
            for n, (caption, path) in enumerate(result.screenshots):
                shot = _screenshot(caption, path)
                if n == 0:  # keep the heading on the same page as the first screenshot
                    shot = KeepTogether([Paragraph("Screenshots", H3), shot])
                story += [shot, Spacer(1, 6)]

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return run.pdf_path
