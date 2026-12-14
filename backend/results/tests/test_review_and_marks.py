from datetime import UTC, datetime
from unittest.mock import patch

import pytest

from academics.test_catalog import client_for, submit
from accounts.models import User
from results.models import ResultSheet
from teaching.models import ModuleEnrollment
from teaching.tests.fixtures import assigned_offering

pytestmark = pytest.mark.django_db


def test_review_exact_evidence_and_released_values() -> None:
    lecturer, offering, section = assigned_offering()
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    student = client_for(User.Role.STUDENT)
    user = User.objects.get(username=User.Role.STUDENT)
    placement = {
        "student_id": str(user.pk),
        "academic_period_id": section["academic_period_id"],
        "curriculum_semester_id": section["curriculum_semester_id"],
        "section_id": section["id"],
        "roll_number": "SYN-01",
    }
    submit(affairs, "semester-enrollments", **placement)
    roster_id = str(ModuleEnrollment.objects.get(semester_enrollment__student=user).pk)
    plan = submit(
        lecturer, "assessment-plans", module_offering_id=offering["id"], allocated_mark="10"
    )
    category = submit(
        lecturer,
        "assessment-categories",
        assessment_plan_id=plan["id"],
        title="Coursework",
        allocated_mark="10",
    )
    item = submit(
        lecturer,
        "assessment-items",
        category_id=category["id"],
        title="Synthetic practical",
        delivery_mode="IN_PERSON",
        submission_types=[],
        raw_max_mark="3",
        allocated_mark="10",
        starts_at="2027-06-01T03:00:00Z",
        ends_at="2027-06-02T03:00:00Z",
    )
    offering_url = f"/api/v1/module-offerings/{offering['id']}/result-sheet/"
    item_url = f"/api/v1/assessment-items/{item['id']}/"
    plan_url = f"/api/v1/assessment-plans/{plan['id']}/"
    assert lecturer.post(plan_url + "publish/", {}, format="json").status_code == 200
    draft = lecturer.post(offering_url, {}, format="json")
    assert draft.status_code == 201
    assert affairs.get(offering_url).status_code == 404
    with patch("django.utils.timezone.now", return_value=datetime(2027, 6, 1, 3, tzinfo=UTC)):
        assert lecturer.post(item_url + "publish/", {}, format="json").status_code == 200
    with patch("django.utils.timezone.now", return_value=datetime(2027, 6, 2, 3, tzinfo=UTC)):
        etag = lecturer.get(item_url + "markbook/")["ETag"]
        bulk = item_url + "marks/bulk/"
        entries = {
            "marks": [{"module_enrollment_id": roster_id, "raw_mark": "1", "status": "GRADED"}]
        }
        first = lecturer.post(bulk, entries, format="json", HTTP_IF_MATCH=etag)
        assert first.status_code == 200, first.data
        assert first.json()["results"][0]["contribution"].startswith("3.333333")
        assert lecturer.post(bulk, entries, format="json", HTTP_IF_MATCH=etag).status_code == 409
        complete = lecturer.post(
            item_url + "complete/", {}, format="json", HTTP_IF_MATCH=first["ETag"]
        )
        assert complete.status_code == 200
        release = lecturer.post(
            item_url + "release-marks/", {}, format="json", HTTP_IF_MATCH=complete["ETag"]
        )
        assert release.status_code == 200
        entry = student.get("/api/v1/me/assessments/").json()["results"][0]
        assert entry["released_mark"]["raw_mark"] == "1.0000"
        progress = student.get("/api/v1/me/progress/", {"module_offering_id": offering["id"]})
        assert progress.status_code == 200
        assert progress.json()["current_achievement"] == "33.33"
        mark_id = first.json()["results"][0]["id"]
        feedback = lecturer.post(
            f"/api/v1/assessment-marks/{mark_id}/feedback/",
            {"comment": "Synthetic feedback", "reason": "Expanded comment"},
            format="json",
            HTTP_IF_MATCH=release["ETag"],
        )
        assert feedback.status_code == 201
        assert student.get(f"/api/v1/assessment-marks/{mark_id}/feedback/").json() == {
            "comment": ""
        }
        path = f"/api/v1/result-sheets/{draft.json()['id']}/"
        submitted = lecturer.post(path + "submit/", {}, format="json", HTTP_IF_MATCH='"1"')
        assert submitted.status_code == 200, submitted.data
        assert submitted.json()["records"][0]["exact_total"] == "10/3"
        assert (
            lecturer.post(bulk, entries, format="json", HTTP_IF_MATCH=feedback["ETag"]).status_code
            == 409
        )
        assert (
            lecturer.post(path + "verify/", {}, format="json", HTTP_IF_MATCH='"2"').status_code
            == 403
        )
        verified = affairs.post(path + "verify/", {}, format="json", HTTP_IF_MATCH='"2"')
        assert verified.status_code == 200
        locked = affairs.post(path + "lock/", {}, format="json", HTTP_IF_MATCH='"3"')
        assert locked.status_code == 200
        assert locked.json()["status"] == "LOCKED"
        assert ResultSheet.objects.get(pk=draft.json()["id"]).snapshots.count() == 1
