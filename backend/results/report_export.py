from dataclasses import dataclass
from html import escape
from io import BytesIO

from .models import Announcement

XLSX_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PDF_TYPE = "application/pdf"
UNIVERSITY = "ကွန်ပျူတာတက္ကသိုလ်(ဟင်္သာတ) — University of Computer Studies, Hinthada"


@dataclass
class Table:
    label: str
    name: str
    headers: list[str]
    rows: list[list[str | int]]
    identity_columns: int = 4


def tables(announcement: Announcement) -> list[Table]:
    modules = announcement.report["modules"]
    identity = ["Sr.", "Roll No.", "Program", "Name"]
    show_section = announcement.report.get("version", 1) >= 2
    if show_section:
        identity.append("Section")
    lookup = [{row["placement_id"]: row for row in module["records"]} for module in modules]
    cohort = sorted(
        {k: v for mapping in lookup for k, v in mapping.items()}.values(),
        key=lambda r: (r["program_code"], r.get("section", ""), r["roll_number"]),
    )
    summary = Table(
        "Assessment result summary",
        "Summary",
        identity
        + [f"{module['title']}\n{module['code']} / {module['allocation']}" for module in modules],
        [
            [
                index,
                row["roll_number"],
                row["program_code"],
                row["student_name"],
                *([row["section"]] if show_section else []),
                *[
                    mapping[row["placement_id"]]["total"] if row["placement_id"] in mapping else "—"
                    for mapping in lookup
                ],
            ]
            for index, row in enumerate(cohort, 1)
        ],
    )
    detail = []
    for index, module in enumerate(modules, 1):
        headers = identity + [
            f"{category['title']} / {category['allocation']}" for category in module["categories"]
        ]
        headers += [f"Total / {module['allocation']}", "Exact total"]
        # Stable, unique sheet names independent of user-provided module titles.
        code = "".join(
            character if character.isalnum() or character in "-_" else "_"
            for character in module["code"]
        )
        detail.append(
            Table(
                f"{module['code']} — {module['title']}",
                f"{index} {code}"[:31],
                headers,
                [
                    [
                        number,
                        row["roll_number"],
                        row["program_code"],
                        row["student_name"],
                        *([row["section"]] if show_section else []),
                        *row["category_marks"],
                        row["total"],
                        row["exact_total"],
                    ]
                    for number, row in enumerate(module["records"], 1)
                ],
            )
        )
    for table in [summary, *detail]:
        table.identity_columns = len(identity)
    return [summary, *detail]


def report_title(announcement: Announcement) -> str:
    program = announcement.program_code or "All programs"
    return f"{announcement.report['period_label']} · Semester {announcement.semester} · {program}"


def excel_report(announcement: Announcement) -> bytes:
    import xlsxwriter  # type: ignore[import-untyped]

    buffer = BytesIO()
    with xlsxwriter.Workbook(
        buffer,
        {
            "in_memory": True,
            "strings_to_formulas": False,
            "strings_to_urls": False,
            "strings_to_numbers": False,
        },
    ) as workbook:
        title = workbook.add_format(
            {
                "bold": True,
                "font_size": 14,
                "align": "center",
                "valign": "vcenter",
                "font_name": "Noto Sans Myanmar",
            }
        )
        header = workbook.add_format(
            {
                "bold": True,
                "text_wrap": True,
                "bg_color": "#EAF9FE",
                "border": 1,
                "align": "center",
                "valign": "vcenter",
                "font_name": "Noto Sans Myanmar",
            }
        )
        cell = workbook.add_format(
            {"border": 1, "valign": "vcenter", "text_wrap": True, "font_name": "Noto Sans Myanmar"}
        )
        for table in tables(announcement):
            sheet = workbook.add_worksheet(table.name)
            last = len(table.headers) - 1
            for row_index, text in enumerate((UNIVERSITY, report_title(announcement), table.label)):
                sheet.merge_range(row_index, 0, row_index, last, text, title)
                sheet.set_row(row_index, 30)
            sheet.set_row(3, 72)
            sheet.write_row(3, 0, table.headers, header)
            sheet.set_column(0, 0, 6)
            sheet.set_column(1, 1, 18)
            sheet.set_column(2, 2, 10)
            sheet.set_column(3, 3, 32)
            sheet.set_column(4, last, 32)
            for number, row in enumerate(table.rows, 4):
                sheet.write_number(number, 0, int(row[0]), cell)
                for col, value in enumerate(row[1:], 1):
                    # Preserve exact decimal strings and treat names as literal text.
                    sheet.write_string(number, col, str(value), cell)
                sheet.set_row(number, 34)
            if table.identity_columns == 5:
                sheet.set_column(4, 4, 12)
            sheet.freeze_panes(4, table.identity_columns)
            sheet.autofilter(3, 0, 3 + len(table.rows), last)
            sheet.set_landscape()
            sheet.set_paper(9)
            sheet.fit_to_pages(1, 0)
            sheet.repeat_rows(0, 3)
            sheet.set_header("&COfficial assessment results")
            sheet.set_footer("&LPublished assessment evidence&RPage &P of &N")
    return buffer.getvalue()


def pdf_report(announcement: Announcement) -> bytes:
    from weasyprint import HTML  # type: ignore[import-untyped]

    sections = []
    for table in tables(announcement):
        # Repeat identity columns when a report has more columns than one printed page can hold.
        identity_count = table.identity_columns
        chunk = 9 - identity_count
        for start in range(identity_count, len(table.headers), chunk):
            indexes = [
                *range(identity_count),
                *range(start, min(start + chunk, len(table.headers))),
            ]
            headers = "".join(f"<th>{escape(table.headers[index])}</th>" for index in indexes)
            rows = "".join(
                "<tr>"
                + "".join(f"<td>{escape(str(row[index]))}</td>" for index in indexes)
                + "</tr>"
                for row in table.rows
            )
            sections.append(
                f"<section><h1>{escape(UNIVERSITY)}</h1><p>{escape(report_title(announcement))}</p>"
                f"<h2>{escape(table.label)}</h2><table><thead><tr>{headers}</tr></thead>"
                f"<tbody>{rows}</tbody></table></section>"
            )
    style = """
    @page { size: A4 landscape; margin: 14mm 12mm;
      @bottom-right { content: 'Page ' counter(page); } }
    body { font-family: 'Noto Sans Myanmar', 'DejaVu Sans', sans-serif;
      font-size: 9pt; color: #102D40; }
    h1 { font-size: 13pt; text-align: center; margin: 0 0 5mm; } p, h2 { text-align: center; }
    h2 { font-size: 11pt; } section + section { break-before: page; }
    table { border-collapse: collapse; width: 100%; table-layout: fixed; }
    th, td { border: 0.5pt solid #839aa5; padding: 3pt;
      overflow-wrap: anywhere; vertical-align: top; }
    th { background: #EAF9FE; text-align: center; white-space: pre-line; }
    th:nth-child(1) { width: 4%; } th:nth-child(2) { width: 11%; }
    th:nth-child(3) { width: 8%; } th:nth-child(4) { width: 22%; }
    thead { display: table-header-group; } tr { break-inside: avoid; }
    """
    payload = HTML(
        string=(
            f"<!doctype html><html><head><meta charset='utf-8'><style>{style}</style></head>"
            f"<body>{''.join(sections)}</body></html>"
        )
    ).write_pdf()
    if not isinstance(payload, bytes):
        raise RuntimeError("PDF rendering did not return bytes.")
    return payload
