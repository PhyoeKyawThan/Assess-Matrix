"""Versioned, dependency-free XLSX template generation for term setup."""

import re
from io import BytesIO
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

from django.http import HttpResponse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, ValidationError

from academics.models import AcademicYear, CurriculumModule, Term
from academics.permissions import CatalogPermission

TEMPLATE_VERSION = "1.1"
CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _cell(value, column, row):
    ref = f"{column}{row}"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f'<c r="{ref}"><v>{value}</v></c>'
    return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{escape(str(value))}</t></is></c>'


def _sheet(rows):
    xml_rows = []
    for row_number, values in enumerate(rows, start=1):
        cells = "".join(_cell(value, chr(64 + index), row_number) for index, value in enumerate(values, start=1))
        xml_rows.append(f'<row r="{row_number}">{cells}</row>')
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{"".join(xml_rows)}</sheetData></worksheet>')


def build_workbook(year, term_number, term=None):
    mappings = CurriculumModule.objects.filter(is_active=True, program_semester__is_active=True, module__is_active=True).select_related(
        "module", "program_semester__program"
    ).order_by("program_semester__program__code", "program_semester__semester_number", "module__code")
    assignment_rows = [["program_code", "semester_number", "module_code", "module_name", "section_code", "lecturer_email", "lecturer_name"]]
    assignment_rows.extend([
        [mapping.program_semester.program.code, mapping.program_semester.semester_number,
         mapping.module.code, mapping.module.name, "", "", ""]
        for mapping in mappings
    ])

    sheets = [
        ("Instructions", [["template_version", TEMPLATE_VERSION], ["academic_year_id", str(year.pk)],
                          ["term_id", str(term.pk) if term else ""], ["term_number", term_number],
                          ["Workbook scope", "Term placements and module assignments only. Academic year and term dates are managed separately in Academic setup. Do not add accounts, assessment items, marks, or progression."],
                          ["Academic Calendar mapping", "Use Academic Calendar dates to configure the academic year and term in Academic setup; these dates are not imported from this workbook."],
                          ["Source workbook sheets", "Copy only the selected term's rows from T1 Enrollments or T2 Enrollments into Placements, and from T1 Assignments or T2 Assignments into ModuleAssignments. Do not add the source workbook's other sheets."],
                          ["Student column mapping", "Use Students.email as student_email; map student_name or full_name to display_name, semester to semester_number, and section to section_code. student_id is not used."],
                          ["Lecturer column mapping", "Use Lecturers.email as lecturer_email and lecturer_name or full_name as lecturer_name. lecturer_id is not used. Module title maps to module_name; include program_code and semester_number from the matching active catalog mapping."],
                          ["Identity", "Use normalized email as the student/lecturer account identity. New accounts require display_name or lecturer_name; existing profile names are preserved."],
                          ["Roster rule", "One row per student for this term. Keep roll_number as text to preserve leading zeros."],
                          ["Assignments", "Each program_code, semester_number and module_code row is an explicit active curriculum mapping; use exact section codes. The rows below are prefilled from active catalog mappings."],
                          ["Required sheets", "Keep the exact sheet names and headers: Instructions, Placements, and ModuleAssignments."],
                          ["Version", f"Assess Matrix term setup workbook {TEMPLATE_VERSION}"]]),
        ("Placements", [["student_email", "display_name", "program_code", "semester_number", "roll_number", "section_code"]]),
        ("ModuleAssignments", assignment_rows),
    ]

    return workbook_bytes(sheets)


def workbook_bytes(sheets):
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>' + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(1, len(sheets) + 1)) + '</Types>')
        archive.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        workbook_sheets = "".join(f'<sheet name="{name}" sheetId="{i}" r:id="rId{i}"/>' for i, (name, _) in enumerate(sheets, start=1))
        archive.writestr("xl/workbook.xml", '<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>' + workbook_sheets + '</sheets></workbook>')
        relationships = "".join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(sheets) + 1))
        archive.writestr("xl/_rels/workbook.xml.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + relationships + '</Relationships>')
        for index, (_, rows) in enumerate(sheets, start=1):
            archive.writestr(f"xl/worksheets/sheet{index}.xml", _sheet(rows))
    return output.getvalue()


@api_view(["GET"])
@permission_classes([CatalogPermission])
def academic_template(request):
    raw_year = request.query_params.get("academic_year_id", "")
    raw_number = request.query_params.get("term_number", "")
    try:
        year_id = int(raw_year)
        term_number = int(raw_number)
        if term_number not in (1, 2):
            raise ValueError
    except (TypeError, ValueError):
        raise ValidationError({"query": "academic_year_id and term_number (1 or 2) are required."}) from None
    try:
        year = AcademicYear.objects.get(pk=year_id)
    except AcademicYear.DoesNotExist:
        raise NotFound("Academic year not found.") from None
    term = Term.objects.filter(academic_year_id=year.pk, term_number=term_number).first()

    response = HttpResponse(build_workbook(year, term_number, term), content_type=CONTENT_TYPE)
    safe_label = re.sub(r"[^A-Za-z0-9._-]+", "-", year.label).strip(".-") or str(year.pk)
    response["Content-Disposition"] = f'attachment; filename="assess-matrix-term-{safe_label}-T{term_number}-v{TEMPLATE_VERSION}.xlsx"'
    response["Cache-Control"] = "private, no-store"
    return response
