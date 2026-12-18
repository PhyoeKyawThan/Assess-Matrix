from datetime import timedelta

import pytest
from rest_framework.test import APIClient

from academics.models import AcademicPeriod
from academics.test_catalog import client_for, validate_response
from academics.tests.test_cohort_import import groups
from academics.tests.test_workbook import fixture_file
from academics.tests.test_workbook_year import apply
from accounts.models import User
from assessments.models import AssessmentCategory, AssessmentItem, AssessmentPlan
from marking.models import Mark
from notifications.models import Notification
from submissions.models import Attachment, Extension, PrivateFile, Submission
from teaching.models import ModuleOffering

pytestmark = pytest.mark.django_db


def actor(username: str) -> APIClient:
    client = APIClient()
    client.force_authenticate(User.objects.get(username=username))
    return client


def task(offering: ModuleOffering) -> AssessmentItem:
    plan = AssessmentPlan.objects.create(
        module_offering=offering, allocated_mark=10, state="PUBLISHED"
    )
    category = AssessmentCategory.objects.create(
        assessment_plan=plan, title="Quiz", allocated_mark=10
    )
    period = offering.academic_period
    return AssessmentItem.objects.create(
        category=category,
        title="Quiz",
        delivery_mode="ONLINE",
        raw_max_mark=10,
        allocated_mark=10,
        starts_at=period.starts_at,
        ends_at=period.ends_at - timedelta(days=1),
        submission_types=["TEXT"],
    )


def test_same_module_reassignment_and_repeated_labels_never_grant_access() -> None:
    admin = client_for(User.Role.ADMIN)
    data = groups()
    data["T1 Enrollments"][2][-1] = "A"
    data["T1 Assignments"][2] = ["M1", "L2", "CT", "A"]
    data["T2 Enrollments"] = [["S1", "CS", 3, "014", "A"]]
    data["T2 Assignments"] = [["M1", "L2", "CS", "A"]]
    apply(admin, fixture_file(data), 1)
    apply(admin, fixture_file(data), 2)
    first = actor("L1")
    own = ModuleOffering.objects.get(teaching_assignment__lecturer__username="L1")
    for path in ("module-enrollments", "module-offerings", "teaching-assignments"):
        rows = first.get(f"/api/v1/{path}/", {"page_size": 1}).json()
        assert rows["count"] == 1 and not rows["next"]
        validate_response(f"/{path}/", rows)
    for excluded in ModuleOffering.objects.filter(teaching_assignment__lecturer__username="L2"):
        assert first.get(f"/api/v1/module-offerings/{excluded.pk}/").status_code == 404
        assert (
            first.get(f"/api/v1/module-enrollments/{excluded.roster.get().pk}/").status_code == 404
        )
        assert first.get(f"/api/v1/analytics/module-offerings/{excluded.pk}/").status_code == 404
        assert (
            first.post(
                "/api/v1/assessment-plans/",
                {"module_offering_id": str(excluded.pk), "allocated_mark": "10"},
                format="json",
            ).status_code
            == 404
        )
    url = f"/api/v1/teaching-assignments/{own.teaching_assignment.pk}/"
    assert (
        admin.patch(
            url, {"lecturer_id": str(User.objects.get(username="L2").pk)}, format="json"
        ).status_code
        == 200
    )
    assert first.get(url).status_code == 404
    assert first.get("/api/v1/module-enrollments/").json()["count"] == 0
    assert first.get(f"/api/v1/module-offerings/{own.pk}/").status_code == 404
    assert actor("L2").get(f"/api/v1/module-offerings/{own.pk}/").status_code == 200


def test_scope_includes_files_feedback_notifications_and_whole_mark_batch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin = client_for(User.Role.ADMIN)
    apply(admin, fixture_file(groups()), 1)
    period = AcademicPeriod.objects.get()
    now = period.starts_at + timedelta(days=1)
    monkeypatch.setattr("django.utils.timezone.now", lambda: now)
    lecturer, second = actor("L1"), actor("L2")
    offerings = ModuleOffering.objects.filter(module__code="M1")
    a, b, ct = (offerings.get(section=value) for value in ("A", "B", ""))
    assert lecturer.get("/api/v1/module-enrollments/", {"section": ""}).json()["count"] == 1
    own = task(a)
    foreign = task(b)
    item_url = f"/api/v1/assessment-items/{own.pk}/"
    other_url = f"/api/v1/assessment-items/{foreign.pk}/"
    assert lecturer.post(item_url + "publish/", {}, format="json").status_code == 200
    assert list(Notification.objects.values_list("user__username", flat=True)) == ["S1"]
    assert second.post(other_url + "publish/", {}, format="json").status_code == 200
    assert actor("S3").get("/api/v1/me/assessments/").json()["count"] == 0
    row = b.roster.get()
    submission = Submission.objects.create(
        assessment_item=foreign, module_enrollment=row, submitted_at=now
    )
    attached = PrivateFile.objects.create(
        storage_key="private/synthetic",
        name="demo.pdf",
        content_type="application/pdf",
        size=5,
        sha256="a" * 64,
        scanned_at=now,
    )
    Attachment.objects.create(assessment_item=foreign, file=attached)
    ext = Extension.objects.create(
        assessment_item=foreign, module_enrollment=row, ends_at=period.ends_at, reason="Demo"
    )
    mark = Mark.objects.create(
        assessment_item=foreign, module_enrollment=row, raw_mark=8, status="GRADED"
    )
    result = f"/api/v1/module-offerings/{b.pk}/result-sheet/"
    assert second.post(result, {}, format="json").status_code == 201
    for url in (
        result,
        other_url,
        other_url + "submissions/",
        other_url + "attachments/",
        other_url + "markbook/",
        f"/api/v1/submissions/{submission.pk}/versions/",
        f"/api/v1/files/{attached.pk}/download/",
        f"/api/v1/assessment-extensions/{ext.pk}/",
        f"/api/v1/assessment-marks/{mark.pk}/feedback/",
        f"/api/v1/assessment-plans/{foreign.category.assessment_plan_id}/",
    ):
        assert lecturer.get(url).status_code == 404, url
    assert lecturer.post(result, {}, format="json").status_code == 404
    revision = lecturer.get(item_url + "markbook/")["ETag"]
    for other in (b, ct):
        rows = [
            {"module_enrollment_id": str(o.roster.get().pk), "raw_mark": "9", "status": "GRADED"}
            for o in (a, other)
        ]
        response = lecturer.post(
            item_url + "marks/bulk/", {"marks": rows}, format="json", HTTP_IF_MATCH=revision
        )
        assert response.status_code == 400 and not own.marks.exists()
        assert lecturer.get(item_url + "markbook/")["ETag"] == revision
