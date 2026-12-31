from io import BytesIO

from django.http import HttpResponse
from rest_framework.decorators import api_view
from rest_framework.exceptions import ValidationError

from academics.import_template import workbook_bytes
from assessments.common import STAFF_ROLES, audit, request_digest, require_role
from results.api import find_publication
from results.evidence import ensure
from results.models import ResultSnapshot


def pdf(pub, rows):
    # Only the PDF export requires system Cairo, Pango and the report fonts.
    try:
        import cairocffi as cairo
        import pangocairocffi
        import pangocffi as pango
    except (ImportError, OSError) as exc:
        from core.errors import ServiceUnavailable
        raise ServiceUnavailable("pdf_unavailable", "The PDF renderer is unavailable.") from exc

    stream = BytesIO()
    surface = cairo.PDFSurface(stream, 842, 595)
    surface.set_metadata(cairo.PDF_METADATA_CREATE_DATE, pub.published_at.isoformat())
    surface.set_metadata(cairo.PDF_METADATA_TITLE, f"Assess-Matrix publication {pub.pk}")
    ctx = cairo.Context(surface)

    def label(x, y, width, value, size=9, bold=False):
        layout = pangocairocffi.create_layout(ctx)
        font = pango.FontDescription()
        font.family = "Noto Sans, Noto Sans Myanmar, sans-serif"
        font.set_absolute_size(pango.units_from_double(size))
        if bold:
            font.weight = pango.Weight.BOLD
        layout.font_description = font
        layout.text = " ".join(str(value).split())
        span = pango.units_to_double(layout.get_size()[0])
        ctx.save()
        ctx.translate(x, y)
        ctx.scale(min(1, width / max(span, 1)), 1)
        pangocairocffi.show_layout(ctx, layout)
        ctx.restore()

    columns = [(30, 54, "Record"), (90, 105, "Roll"), (202, 148, "Student"), (358, 78, "Program"),
               (442, 50, "Section"), (498, 144, "Module"), (652, 68, "Obtained"), (730, 72, "Allocated")]
    for index, row in enumerate(rows):
        data = row.evidence
        if index % 20 == 0:
            if index:
                ctx.show_page()
            ctx.set_source_rgb(0.04, 0.17, 0.27)
            label(30, 23, 600, f"Assess-Matrix   /   Official results   /   {data['academic_year']}   Term {data['term']}", 17, True)
            label(30, 53, 690, f"Publication {pub.pk}     {pub.scope_code}     Published {pub.published_at.isoformat()}", 10)
            label(745, 30, 66, f"Page {index // 20 + 1}", 10)
            ctx.rectangle(24, 80, 794, 24)
            ctx.fill()
            ctx.set_source_rgb(1, 1, 1)
            for x, width, heading in columns:
                label(x, 85, width, heading, bold=True)
        y = 105 + 22 * (index % 20)
        if index % 2 == 0:
            ctx.set_source_rgb(0.94, 0.96, 0.98)
            ctx.rectangle(24, y, 794, 22)
            ctx.fill()
        ctx.set_source_rgb(0.05, 0.13, 0.2)
        values = [row.pk, data["roll"], data["name"], f"{data['program']} / {data['semester']}",
                  data["section"], data["module"], data["obtained"], data["allocated"]]
        for (x, width, _), value in zip(columns, values, strict=True):
            label(x, y + 4, width, value)
    surface.finish()
    return stream.getvalue()


@api_view(["GET"])
def export(request, publication_id):
    require_role(request, STAFF_ROLES)
    pub = find_publication(publication_id)
    ensure(pub.state == "published", "Only published results can be exported.")
    rows = list(ResultSnapshot.objects.filter(publication_entry__publication=pub).order_by("result_sheet_id", "module_enrollment_id"))
    ensure(rows and all(request_digest(row.evidence) == row.evidence_digest for row in rows)
           and request_digest([(row.pk, row.evidence_digest) for row in rows]) == pub.manifest_digest,
           "The published evidence failed verification.")
    fmt = request.query_params.get("format")
    if fmt == "xlsx":
        fields = ["academic_year", "term", "program", "semester", "section", "roll", "student_id",
                  "name", "module", "module_name", "obtained", "allocated"]
        table = [["snapshot_id", *fields, "evidence_digest"]]
        detail = [["snapshot_id", "category", "code", "name", "state", "obtained", "allocated"]]
        for row in rows:
            table.append([str(row.pk), *[str(row.evidence[k]) for k in fields], row.evidence_digest])
            for grade in row.evidence["items"]:
                detail.append([str(row.pk), *[grade[k] for k in detail[0][1:]]])
        content = workbook_bytes([("Results", table), ("Items", detail)])
    elif fmt == "pdf":
        content = pdf(pub, rows)
    else:
        raise ValidationError({"format": "Choose pdf or xlsx."})
    audit(request, "publication_exported", "publication", pub.pk, {"format": fmt})
    response = HttpResponse(content, content_type="application/octet-stream")
    response["Content-Disposition"] = f'attachment; filename="results-{pub.pk}.{fmt}"'
    response["Cache-Control"] = "private, no-store"
    return response
