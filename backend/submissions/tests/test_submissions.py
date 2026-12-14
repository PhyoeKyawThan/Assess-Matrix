from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from academics.test_catalog import client_for, submit
from accounts.models import User
from notifications.models import Notification
from notifications.reminders import queue_due_reminders
from teaching.models import ModuleEnrollment
from teaching.tests.fixtures import assigned_offering

pytestmark = pytest.mark.django_db


def test_versions_retry_deadline_and_private_media(settings, tmp_path: Path) -> None:
    settings.MEDIA_ROOT = tmp_path
    lecturer, offering, section = assigned_offering()
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    student = client_for(User.Role.STUDENT)
    owner = User.objects.get(username=User.Role.STUDENT)
    submit(
        affairs,
        "semester-enrollments",
        student_id=str(owner.pk),
        academic_period_id=section["academic_period_id"],
        curriculum_semester_id=section["curriculum_semester_id"],
        section_id=section["id"],
        roll_number="SYN-01",
    )
    plan = submit(
        lecturer,
        "assessment-plans",
        module_offering_id=offering["id"],
        allocated_mark="10",
    )
    category = submit(
        lecturer,
        "assessment-categories",
        assessment_plan_id=plan["id"],
        title="Synthetic coursework",
        allocated_mark="10",
    )
    item = submit(
        lecturer,
        "assessment-items",
        category_id=category["id"],
        title="Synthetic task",
        delivery_mode="ONLINE",
        submission_types=["TEXT", "FILE"],
        raw_max_mark="20",
        allocated_mark="10",
        starts_at="2027-06-01T03:00:00Z",
        ends_at="2027-06-02T03:00:00Z",
    )
    item_path = f"/api/v1/assessment-items/{item['id']}/"
    materials = item_path + "attachments/"
    endpoint = item_path + "submissions/"
    other = APIClient()
    other.force_authenticate(
        User.objects.create_user(username="other-student", role=User.Role.STUDENT)
    )
    assert other.get(materials).status_code == 404
    assert student.get(materials).status_code == 404
    pdf = b"%PDF-1.0\nsynthetic data"
    with patch("submissions.services.scan"):
        uploaded = lecturer.post(
            materials,
            {"file": SimpleUploadedFile("material.pdf", pdf)},
            format="multipart",
        )
    assert uploaded.status_code == 201, uploaded.data
    file_path = f"/api/v1/files/{uploaded.json()['id']}/download/"
    assert student.get(file_path).status_code == 404
    assert affairs.get(file_path).status_code == 403
    plan_path = f"/api/v1/assessment-plans/{plan['id']}/"
    assert lecturer.post(plan_path + "publish/", {}, format="json").status_code == 200
    with patch("django.utils.timezone.now", return_value=datetime(2027, 6, 1, 3, tzinfo=UTC)):
        assert lecturer.post(item_path + "publish/", {}, format="json").status_code == 200
        key = str(uuid4())
        payload = {"text": "First version"}
        created = student.post(endpoint, payload, format="multipart", HTTP_IDEMPOTENCY_KEY=key)
        assert created.status_code == 201, created.data
        retry = student.post(endpoint, payload, format="multipart", HTTP_IDEMPOTENCY_KEY=key)
        assert retry.status_code == 200
        assert retry.json() == created.json()
        conflict = student.post(
            endpoint,
            {"text": "Different"},
            format="multipart",
            HTTP_IDEMPOTENCY_KEY=key,
        )
        assert conflict.status_code == 409
        downloaded = student.get(file_path)
        assert downloaded.status_code == 200
        assert downloaded["Cache-Control"] == "private, no-store"
        assert b"".join(downloaded.streaming_content) == pdf
        assert other.get(file_path).status_code == 404
    submission = f"/api/v1/submissions/{created.json()['id']}/"
    versions = submission + "versions/"
    assert other.get(versions).status_code == 404
    with patch("django.utils.timezone.now", return_value=datetime(2027, 6, 2, 3, tzinfo=UTC)):
        key = str(uuid4())
        data = {"text": "Second version"}
        assert (
            student.post(versions, data, format="multipart", HTTP_IDEMPOTENCY_KEY=key).status_code
            == 409
        )
        roster = ModuleEnrollment.objects.get(semester_enrollment__student=owner)
        submit(
            lecturer,
            "assessment-extensions",
            assessment_item_id=item["id"],
            module_enrollment_id=str(roster.pk),
            ends_at="2027-06-03T03:00:00Z",
            reason="Accommodation",
        )
        assert student.get("/api/v1/me/assessments/").json()["results"][0]["state"] == "OPEN"
        data["files"] = SimpleUploadedFile("coursework.pdf", pdf)
        with patch("submissions.services.scan"):
            updated = student.post(versions, data, format="multipart", HTTP_IDEMPOTENCY_KEY=key)
        assert updated.status_code == 201, updated.data
        assert [row["sequence"] for row in lecturer.get(versions).json()["results"]] == [2, 1]

    for username in ("original-deadline", "extended-deadline"):
        participant = User.objects.create_user(username=username, role=User.Role.STUDENT)
        submit(
            affairs,
            "semester-enrollments",
            student_id=str(participant.pk),
            academic_period_id=section["academic_period_id"],
            curriculum_semester_id=section["curriculum_semester_id"],
            section_id=section["id"],
            roll_number=username,
        )
    extended = ModuleEnrollment.objects.get(
        semester_enrollment__student__username="extended-deadline"
    )
    submit(
        lecturer,
        "assessment-extensions",
        assessment_item_id=item["id"],
        module_enrollment_id=str(extended.pk),
        ends_at="2027-06-03T03:00:00Z",
        reason="Synthetic extension",
    )
    settings.ASSESSMENT_REMINDER_LEAD_MINUTES = 60
    reminders = Notification.objects.filter(event_key__startswith="assessment-reminder:")
    with patch("django.utils.timezone.now", return_value=datetime(2027, 6, 2, 2, tzinfo=UTC)):
        queue_due_reminders()
        queue_due_reminders()
    assert list(reminders.values_list("user__username", flat=True)) == ["original-deadline"]
    with patch("django.utils.timezone.now", return_value=datetime(2027, 6, 3, 2, tzinfo=UTC)):
        queue_due_reminders()
    assert sorted(reminders.values_list("user__username", flat=True)) == [
        "extended-deadline",
        "original-deadline",
    ]

    peer = APIClient()
    peer.force_authenticate(User.objects.get(username="original-deadline"))
    peer_submissions = peer.get(endpoint)
    assert peer_submissions.status_code == 200
    assert peer_submissions.json()["results"] == []
    assert peer.get(submission).status_code == 404
    assert peer.get(versions).status_code == 404

    submission_file_path = f"/api/v1/files/{updated.json()['files'][0]['id']}/download/"
    assert peer.get(submission_file_path).status_code == 404
    for client in (student, lecturer):
        response = client.get(submission_file_path)
        assert response.status_code == 200
        assert b"".join(response.streaming_content) == pdf
