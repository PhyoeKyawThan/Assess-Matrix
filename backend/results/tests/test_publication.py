from datetime import timedelta
from decimal import Decimal
from io import BytesIO

import pytest
from django.utils import timezone
from python_calamine import CalamineWorkbook
from rest_framework.test import APIClient

from academics.test_catalog import client_for, submit, validate_response
from accounts.models import User
from assessments.models import AssessmentCategory, AssessmentItem, AssessmentPlan
from marking.models import Mark
from results.models import Announcement, PublishedResult, ResultSheet, ReviewSnapshot
from results.services import build_evidence
from teaching.models import ModuleOffering
from teaching.tests.fixtures import assigned_offering

pytestmark = pytest.mark.django_db


def test_legacy_shared_publication_is_isolated_and_rejects_overlapping_drafts() -> None:
    _, _, period = assigned_offering()
    admin = client_for(User.Role.ADMIN)
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    module = submit(admin, "modules", code="SYN-301", title="Synthetic computing", semester=3)
    students = {}
    for program in ("CS", "CT"):
        student = User.objects.create_user(username=f"synthetic-{program}", role=User.Role.STUDENT)
        students[program] = student
        ModuleOffering.objects.create(
            module_id=module["id"],
            academic_period_id=period["academic_period_id"],
            program_code=program,
        )
        submit(
            affairs,
            "semester-enrollments",
            student_id=str(student.pk),
            academic_period_id=period["academic_period_id"],
            program_code=program,
            semester=3,
            roll_number="SYN-01",
        )
    # Reproduce an untouched mixed-program offering from before the migration.
    offerings = ModuleOffering.objects.filter(
        module_id=module["id"], academic_period_id=period["academic_period_id"]
    )
    offering = offerings.get(program_code="CS")
    old_ct = offerings.get(program_code="CT")
    old_ct.roster.update(module_offering=offering)
    old_ct.delete()
    offering.program_code = "LEGACY"
    offering.save(update_fields=["program_code"])
    plan = AssessmentPlan.objects.create(
        module_offering=offering, allocated_mark=Decimal("10"), state=AssessmentPlan.State.PUBLISHED
    )
    category = AssessmentCategory.objects.create(
        assessment_plan=plan, title="Assignment", allocated_mark=Decimal("10")
    )
    now = timezone.now()
    item = AssessmentItem.objects.create(
        category=category,
        title="Synthetic task",
        delivery_mode=AssessmentItem.Mode.IN_PERSON,
        raw_max_mark=Decimal("10"),
        allocated_mark=Decimal("10"),
        starts_at=now - timedelta(days=1),
        ends_at=now,
        completed_at=now,
    )
    for roster in offering.roster.select_related("semester_enrollment"):
        Mark.objects.create(
            assessment_item=item,
            module_enrollment=roster,
            status=Mark.Status.GRADED,
            raw_mark=Decimal("8" if roster.semester_enrollment.program_code == "CS" else "7"),
        )
    _, evidence = build_evidence(offering)
    for record in evidence:
        # Historical rows predate both scope fields.
        record.pop("program_code")
        record.pop("section")
    sheet = ResultSheet.objects.create(
        module_offering=offering, status=ResultSheet.State.LOCKED, revision=4
    )
    ReviewSnapshot.objects.create(
        sheet=sheet, plan=plan, sheet_revision=2, recorded_at=now, records=evidence
    )
    plan.state = AssessmentPlan.State.COMPLETED
    plan.save(update_fields=["state"])
    options = affairs.get(
        "/api/v1/result-sheets/",
        {"academic_period_id": period["academic_period_id"], "semester": 3, "status": "LOCKED"},
    )
    assert options.status_code == 200 and options.json()["count"] == 1
    payload = {
        "academic_period_id": period["academic_period_id"],
        "semester": 3,
        "result_sheet_ids": [str(sheet.pk)],
    }
    whole = affairs.post("/api/v1/announcements/", {**payload, "program_code": None}, format="json")
    assert whole.status_code == 201
    cs = affairs.post("/api/v1/announcements/", {**payload, "program_code": "CS"}, format="json")
    assert cs.status_code == 201
    assert cs.json()["student_count"] == 1
    assert (
        admin.post(
            "/api/v1/announcements/", {**payload, "program_code": "CS"}, format="json"
        ).status_code
        == 403
    )
    assert (
        affairs.post(
            "/api/v1/announcements/",
            {**payload, "semester": 4, "program_code": "CS"},
            format="json",
        ).status_code
        == 409
    )
    cs_url = f"/api/v1/announcements/{cs.json()['id']}/"
    assert affairs.post(cs_url + "publish/", {}, format="json").status_code == 200
    assert (
        affairs.post(
            f"/api/v1/announcements/{whole.json()['id']}/publish/", {}, format="json"
        ).status_code
        == 409
    )
    assert PublishedResult.objects.count() == 1
    cs_client, ct_client = APIClient(), APIClient()
    cs_client.force_authenticate(students["CS"])
    ct_client.force_authenticate(students["CT"])
    assert cs_client.get("/api/v1/me/results/").json()["results"][0]["total"] == "8"
    assert ct_client.get("/api/v1/me/results/").json()["count"] == 0
    workbook = CalamineWorkbook.from_filelike(BytesIO(affairs.get(cs_url + "export/").content))
    summary = workbook.get_sheet_by_index(0).to_python()
    assert summary[4][2:4] == ["CS", "synthetic-CS"]
    assert len(summary) == 5
    ct = affairs.post("/api/v1/announcements/", {**payload, "program_code": "CT"}, format="json")
    assert ct.status_code == 201
    assert (
        affairs.post(
            f"/api/v1/announcements/{ct.json()['id']}/publish/", {}, format="json"
        ).status_code
        == 200
    )
    assert ct_client.get("/api/v1/me/results/").json()["results"][0]["total"] == "7"
    assert PublishedResult.objects.count() == 2
    assert Announcement.objects.filter(published_at__isnull=False).count() == 2
    validate_response("/announcements/", affairs.get("/api/v1/announcements/").json())
