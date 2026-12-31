from io import BytesIO

from django.http import HttpResponse
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas
from rest_framework.decorators import api_view
from rest_framework.exceptions import ValidationError

from academics.import_template import workbook_bytes
from assessments.common import STAFF_ROLES, audit, request_digest, require_role
from results.api import find_publication
from results.evidence import ensure
from results.models import ResultSnapshot


def pdf(pub, rows):
    stream = BytesIO()
    document = Canvas(stream, pagesize=A4, invariant=True)
    document.setTitle(f"Assess-Matrix publication {pub.pk}")
    for index, row in enumerate(rows):
        if index % 38 == 0:
            if index:
                document.showPage()
            document.setFont("Helvetica-Bold", 14)
            document.drawString(36, 797, f"Assess-Matrix    |    Publication {pub.pk}")
            document.setFont("Helvetica", 9)
            document.drawString(36, 775, f"Published {pub.published_at.isoformat()}    |    Page {index // 38 + 1}")
            document.drawString(36, 748, "Snapshot      Student ID       Roll number                     Module                    Obtained       Allocated")
        data = row.evidence
        y = 725 - 18 * (index % 38)
        for x, width, value in [(36, 54, str(row.pk)), (98, 66, str(row.student_id)), (172, 123, data["roll"]),
                                (303, 100, data["module"]), (416, 54, data["obtained"]), (486, 54, data["allocated"])]:
            # Always retain identifiers when a code requires a non-Latin font.
            value = value if value.isascii() else ascii(value)[1:-1]
            document.setFont("Helvetica", min(9, width / max(1, document.stringWidth(value, "Helvetica", 1))))
            document.drawString(x, y, value)
    document.save()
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
