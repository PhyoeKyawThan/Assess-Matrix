"""Create small, synthetic OOXML/PDF files referenced by the v2 Postman examples."""

from __future__ import annotations

from html import escape
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

HERE = Path(__file__).resolve().parent
FIXTURES = HERE / "fixtures"


def column_name(index: int) -> str:
    result = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        result = chr(65 + remainder) + result
    return result


def make_sheet(rows: list[list[object]]) -> str:
    out = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>', '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>']
    for row_no, row in enumerate(rows, 1):
        cells = []
        for col_no, value in enumerate(row, 1):
            cell_ref = f"{column_name(col_no)}{row_no}"
            if isinstance(value, (int, float)):
                cells.append(f'<c r="{cell_ref}"><v>{value}</v></c>')
            else:
                cells.append(f'<c r="{cell_ref}" t="inlineStr"><is><t>{escape(str(value))}</t></is></c>')
        out.append(f'<row r="{row_no}">{"".join(cells)}</row>')
    out.append("</sheetData></worksheet>")
    return "".join(out)


def workbook(sheets: list[tuple[str, list[list[object]]]], destination: str) -> None:
    FIXTURES.mkdir(parents=True, exist_ok=True)
    content_types = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>', '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>']
    rels = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>', '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">']
    workbook_sheets = []
    for i, (name, _) in enumerate(sheets, 1):
        content_types.append(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>')
        rels.append(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>')
        workbook_sheets.append(f'<sheet name="{escape(name)}" sheetId="{i}" r:id="rId{i}"/>')
    content_types.append("</Types>")
    rels.append("</Relationships>")
    document = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>' + "".join(workbook_sheets) + "</sheets></workbook>"
    root_rels = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'
    with ZipFile(FIXTURES / destination, "w", ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", "".join(content_types))
        archive.writestr("_rels/.rels", root_rels)
        archive.writestr("xl/workbook.xml", document)
        archive.writestr("xl/_rels/workbook.xml.rels", "".join(rels))
        for i, (_, rows) in enumerate(sheets, 1):
            archive.writestr(f"xl/worksheets/sheet{i}.xml", make_sheet(rows))


def synthetic_pdf() -> None:
    text = "Synthetic submission fixture - no real student data."
    content = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for i, obj_data in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf.extend(f"{i} 0 obj\n".encode() + obj_data + b"\nendobj\n")
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    (FIXTURES / "submission-synthetic.pdf").write_bytes(pdf)


def main() -> None:
    workbook([("Instructions", [["template_version", "1.1"], ["academic_year_id", "2001"], ["term_id", "2001"], ["term_number", "1"]]),
              ("Placements", [["student_email", "display_name", "program_code", "semester_number", "roll_number", "section_code"], ["student@example.invalid", "Synthetic Student", "CS", 3, "SYN-001", "A"]]),
              ("ModuleAssignments", [["program_code", "semester_number", "module_code", "module_name", "section_code", "lecturer_email", "lecturer_name"], ["CS", 3, "SYN-CS301", "Synthetic Module", "A", "lecturer@example.invalid", "Synthetic Lecturer"]])], "term-setup-synthetic.xlsx")
    workbook([("Modules", [["code", "name", "semester_number"], ["SYN-CS301", "Synthetic Foundations", 3], ["SYN-CS302", "Synthetic Data", 3]])], "module-catalog-synthetic.xlsx")
    roll_call = [[], [], [], [], ["Third Year (CS) Section (A)"], ["", "Roll Prefix", "Seat", "Student Name"], [], ["", "SYN-CS", 301, "Example Student"]]
    workbook([("3CS (A)", roll_call)], "student-rollcall-synthetic.xlsx")
    workbook([("AssessmentPlans", [["program_code", "semester_number", "module_code", "total_mark", "scheduled_start_at", "scheduled_end_at"],
              ["CS", 3, "SYN-CS301", "40.00", "2027-01-10T09:00:00+06:30", "2027-04-20T17:00:00+06:30"]]),
              ("PlanCategories", [["program_code", "semester_number", "module_code", "category_code", "allocated_marks", "position"],
              ["CS", 3, "SYN-CS301", "SYN-ASSIGN", "10.00", 1], ["CS", 3, "SYN-CS301", "SYN-PRACTICAL", "15.00", 2],
              ["CS", 3, "SYN-CS301", "SYN-TUTORIAL", "10.00", 3], ["CS", 3, "SYN-CS301", "SYN-QUIZ", "5.00", 4]]),
              ("AssessmentItems", [["program_code", "semester_number", "module_code", "section_code", "item_code", "item_name", "category_code", "distributed_mark", "mode_code", "opens_at", "closes_at"],
              ["CS", 3, "SYN-CS301", "A", "QUIZ-01", "Synthetic quiz", "SYN-QUIZ", "5.00", "online", "2027-02-01T09:00:00+06:30", "2027-02-05T17:00:00+06:30"],
              ["CS", 3, "SYN-CS301", "B", "QUIZ-01", "Synthetic quiz", "SYN-QUIZ", "5.00", "in_person", "2027-02-02T09:00:00+06:30", "2027-02-06T17:00:00+06:30"]])], "assessment-setup-synthetic.xlsx")
    workbook([("Markbook", [["student_email", "roll_number", "item_code", "total_mark", "grading_state", "feedback"], ["student@example.invalid", "SYN-001", "QUIZ-01", "8.50", "graded", "Synthetic feedback"]])], "markbook-synthetic.xlsx")
    synthetic_pdf()
    print("Created five synthetic contract fixtures")


if __name__ == "__main__":
    main()
