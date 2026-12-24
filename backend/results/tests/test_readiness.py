from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from django.db import connection, connections

from academics.test_catalog import client_for, validate_response
from academics.tests.test_import_api import upload
from academics.tests.test_workbook import fixture_file, sample
from academics.tests.test_workbook_year import apply
from accounts.models import User
from results.models import Announcement, ResultSheet
from results.report_export import tables
from teaching.models import ModuleOffering
from teaching.tests.test_cohort_access import actor, task

pytestmark = pytest.mark.django_db


def workbook():
    data = sample()
    data["Students"].append(["S002", "Second", ""])
    data["Lecturers"].append(["L002", "Teacher Two", ""])
    data["Modules"].extend([["A", "Option A", 1, "CST"], ["B", "Option B", 1, "CST"], ["N", "Other", 1, "CST"]])
    data["T1 Enrollments"].append(["S002", "CST", 1, "002", ""])
    data["T1 Assignments"] += [["A", "L001", "CST", ""], ["B", "L002", "CST", ""], ["CS-1", "L002", "CST", ""]]
    return data


def test_semester_mapping_enrolls_all_modules_and_is_idempotent():
    admin = client_for(User.Role.ADMIN)
    data = workbook()
    apply(admin, fixture_file(data), 1)
    for code in ("CS-1", "A", "B", "N"):
        assert ModuleOffering.objects.get(module__code=code).roster.count() == 2
    assert all(
        not r["created"] and not r["updated"] for r in upload(admin, fixture_file(data))["summary"]
    )


@pytest.mark.django_db(transaction=True)
def test_team_signoff_and_return(monkeypatch):
    admin = client_for(User.Role.ADMIN)
    apply(admin, fixture_file(workbook()), 1)
    offering = ModuleOffering.objects.get(module__code="CS-1")
    a, b = actor("L001"), actor("L002")
    item = task(offering)
    period = offering.academic_period
    url = f"/api/v1/assessment-items/{item.pk}/"
    monkeypatch.setattr("django.utils.timezone.now", lambda: period.starts_at + timedelta(hours=1))
    assert a.post(url + "publish/", {}, format="json").status_code == 200
    monkeypatch.setattr("django.utils.timezone.now", lambda: period.ends_at)
    marks = [
        {"module_enrollment_id": str(m.pk), "raw_mark": "7", "status": "GRADED"}
        for m in offering.roster.all()
    ]
    etag = a.get(url + "markbook/")["ETag"]
    grade = b.post(url + "marks/bulk/", {"marks": marks}, format="json", HTTP_IF_MATCH=etag)
    assert (
        a.post(url + "marks/bulk/", {"marks": marks}, format="json", HTTP_IF_MATCH=etag).status_code
        == 409
    )
    completed = a.post(url + "complete/", {}, format="json", HTTP_IF_MATCH=grade["ETag"])
    path = f"/api/v1/module-offerings/{offering.pk}/result-sheet/"
    sheet = a.post(path, {}, format="json").json()
    base = f"/api/v1/result-sheets/{sheet['id']}/"

    def send(client, rev, action="submit", **body):
        return client.post(base + action + "/", body, format="json", HTTP_IF_MATCH=f'"{rev}"')

    first = send(a, 1)
    assert first.json()["status"] == "DRAFT" and first.json()["my_ready"]
    validate_response("/result-sheets/{id}/submit/", first.json(), "post")
    assert not send(a, 1, withdraw=True).json()["ready_by"]
    assert send(a, 1).json()["my_ready"]
    marks[0]["raw_mark"] = "8"
    assert (
        b.post(
            url + "marks/bulk/", {"marks": marks}, format="json", HTTP_IF_MATCH=completed["ETag"]
        ).status_code
        == 200
    )
    assert send(b, 1).status_code == 409
    assert not b.get(path).json()["ready_by"]
    assert send(b, 2).json()["status"] == "DRAFT"
    assert send(a, 2).json()["status"] == "SUBMITTED"
    assert send(a, 2).status_code == 409
    assert admin.get(path).status_code == 200
    filters = {
        "academic_year": period.academic_year.name,
        "term": 1,
        "semester": 1,
        "section": "",
        "program_code": "CST",
        "module_code": "CS-1",
        "status": "SUBMITTED",
    }
    queue = admin.get("/api/v1/result-sheets/", filters).json()
    validate_response("/result-sheets/", queue)
    assert queue["count"] == 1 and len(queue["results"][0]["ready_by"]) == 2
    assert admin.get("/api/v1/result-sheets/", {**filters, "section": "A"}).json()["count"] == 0
    assert send(admin, 3, "return").status_code == 400
    assert not send(admin, 3, "return", reason="Review").json()["ready_by"]

    def approve(client):
        try:
            return send(client, 4).json()["status"]
        finally:
            connections.close_all()

    if connection.vendor == "mysql":
        with ThreadPoolExecutor(max_workers=2) as pool:
            assert sorted(pool.map(approve, [a, b])) == ["RETURNED", "SUBMITTED"]
    else:
        assert send(a, 4).json()["status"] == "RETURNED"
        assert send(b, 4).json()["status"] == "SUBMITTED"
    assert send(admin, 5, "verify").status_code == 200
    assert send(client_for(User.Role.STUDENT_AFFAIRS), 5, "verify").status_code == 409
    assert send(admin, 6, "lock").json()["status"] == "LOCKED"
    assert ResultSheet.objects.get().snapshots.count() == 2


def test_sparse_summary_preserves_zero():
    def module(code):
        return {
            "code": code,
            "title": code,
            "allocation": "10",
            "categories": [],
            "records": [
                {
                    "placement_id": code,
                    "roll_number": code,
                    "program_code": "CS",
                    "section": "A",
                    "student_name": "Synthetic",
                    "total": "0",
                    "exact_total": "0/1",
                    "category_marks": [],
                }
            ],
        }

    report = Announcement(report={"version": 2, "modules": [module("A"), module("B")]})
    assert [r[-2:] for r in tables(report)[0].rows] == [["0", "—"], ["—", "0"]]
