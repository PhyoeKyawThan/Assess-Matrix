from datetime import timedelta
from io import BytesIO

import pytest
from python_calamine import CalamineWorkbook

from academics.models import AcademicPeriod
from academics.test_catalog import client_for, validate_response
from academics.tests.test_cohort_import import groups
from academics.tests.test_workbook import fixture_file, sample
from academics.tests.test_workbook_year import apply
from accounts.models import User
from results.models import Announcement, PublishedResult, ReviewSnapshot
from results.report_export import tables
from teaching.models import ModuleOffering
from teaching.tests.test_cohort_access import actor, task

pytestmark = pytest.mark.django_db


def locked_classes(
    monkeypatch: pytest.MonkeyPatch, incompatible: bool = False, data=None
) -> tuple[str, list[str]]:
    admin = client_for(User.Role.ADMIN)
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    if data is None:
        data = groups()
        data["Modules"] = data["Modules"][:1]
    apply(admin, fixture_file(data), 1)
    period = AcademicPeriod.objects.get()
    ids = []
    for offering in ModuleOffering.objects.all().order_by("program_code", "section"):
        team = [actor(t.lecturer.username) for t in offering.teachers.all()]
        teacher = team[0]
        item = task(offering)
        if incompatible and offering.section == "B":
            item.category.title = "Different category"
            item.category.save(update_fields=["title"])
        url = f"/api/v1/assessment-items/{item.pk}/"
        monkeypatch.setattr(
            "django.utils.timezone.now", lambda: period.starts_at + timedelta(hours=1)
        )
        assert teacher.post(url + "publish/", {}, format="json").status_code == 200
        monkeypatch.setattr("django.utils.timezone.now", lambda: period.ends_at)
        revision = teacher.get(url + "markbook/")["ETag"]
        grades = [
            {
                "module_enrollment_id": str(entry.pk),
                "raw_mark": str(7 + len(ids)),
                "status": "GRADED",
            }
            for entry in offering.roster.all()
        ]
        marks = teacher.post(
            url + "marks/bulk/", {"marks": grades}, format="json", HTTP_IF_MATCH=revision
        )
        completed = teacher.post(url + "complete/", {}, format="json", HTTP_IF_MATCH=marks["ETag"])
        assert completed.status_code == 200
        draft = teacher.post(
            f"/api/v1/module-offerings/{offering.pk}/result-sheet/", {}, format="json"
        )
        ids.append(draft.json()["id"])
        for n, action in enumerate(("submit", "verify", "lock"), 1):
            if n == 1:
                for colleague in team[1:]:
                    partial = colleague.post(
                        f"/api/v1/result-sheets/{ids[-1]}/submit/",
                        {},
                        format="json",
                        HTTP_IF_MATCH='"1"',
                    )
                    assert partial.json()["status"] == "DRAFT"
            client = teacher if n == 1 else affairs
            response = client.post(
                f"/api/v1/result-sheets/{ids[-1]}/{action}/",
                {},
                format="json",
                HTTP_IF_MATCH=f'"{n}"',
            )
            assert response.status_code == 200, response.data
            validate_response("/result-sheets/{id}/" + action + "/", response.json(), "post")
    return str(period.pk), ids


def test_combine_split_and_unsplit_once_and_preserve_origins(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    period, ids = locked_classes(monkeypatch)
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    url = "/api/v1/announcements/"
    data = {
        "academic_period_id": period,
        "semester": 3,
        "program_code": None,
        "result_sheet_ids": ids,
    }
    for incomplete in [ids[:2], ids[1:]]:
        assert (
            affairs.post(url, {**data, "result_sheet_ids": incomplete}, format="json").status_code
            == 409
        )
    assert (
        affairs.post(url, {**data, "result_sheet_ids": ids + ids[:1]}, format="json").status_code
        == 400
    )
    other = affairs.post(
        url, {**data, "program_code": "CS", "result_sheet_ids": ids[:2]}, format="json"
    )
    assert other.status_code == 201
    created = affairs.post(url, data, format="json")
    assert created.status_code == 201, created.json()
    record = created.json()
    validate_response("/announcements/", record, "post", "201")
    assert record["student_count"] == 3 and len(record["modules"]) == 1
    assert set(record["modules"][0]["result_sheet_ids"]) == set(ids)
    assert (
        affairs.post(url, {**data, "result_sheet_ids": ids[::-1]}, format="json").json() == record
    )
    final = url + record["id"] + "/"
    for _ in range(2):
        assert affairs.post(final + "publish/", {}, format="json").status_code == 200
    assert (
        affairs.post(url + other.json()["id"] + "/publish/", {}, format="json").status_code == 409
    )
    assert PublishedResult.objects.count() == 3
    for name, total, section in [("S1", "7", "A"), ("S2", "8", "B"), ("S3", "9", "")]:
        response = actor(name).get("/api/v1/me/results/").json()
        validate_response("/me/results/", response)
        [row] = response["results"]
        assert row["total"] == total and row["section"] == section
        assert ModuleOffering.objects.get(pk=row["module_offering_id"]).section == section
    book = CalamineWorkbook.from_filelike(BytesIO(affairs.get(final + "export/").content))
    assert len(book.sheet_names) == 2
    summary, detail = [book.get_sheet_by_index(i).to_python() for i in range(2)]
    assert len(summary[3]) == 6 and summary[3][4] == "Section"
    assert [row[4] for row in detail[4:]] == ["A", "B", ""]
    assert [row[-1] for row in summary[4:]] == ["7", "8", "9"]
    assert affairs.get(final + "export/?file_format=pdf").content.startswith(b"%PDF-")
    # A version-one stored report must still use its original four identity columns.
    old = Announcement.objects.get(pk=record["id"])
    del old.report["version"]
    assert "Section" not in tables(old)[0].headers


def test_conflicting_categories_and_duplicate_evidence_block_publication(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    period, ids = locked_classes(monkeypatch, True)
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    data = {
        "academic_period_id": period,
        "semester": 3,
        "program_code": None,
        "result_sheet_ids": ids,
    }
    url = "/api/v1/announcements/"
    rejected = affairs.post(url, data, format="json")
    assert rejected.status_code == 409 and "allocations" in str(rejected.data)
    snapshot = ReviewSnapshot.objects.get(sheet_id=ids[0])
    snapshot.records *= 2
    snapshot.save(update_fields=["records"])
    result = affairs.post(
        url, {**data, "result_sheet_ids": [ids[0]], "program_code": "CS"}, format="json"
    )
    assert result.status_code == 409 and "more than once" in str(result.data)
    assert not Announcement.objects.exists()


def test_snapshot_cannot_disguise_incomplete_items_or_a_different_display_total(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    period, ids = locked_classes(monkeypatch)
    client = client_for(User.Role.STUDENT_AFFAIRS)
    data = {
        "academic_period_id": period,
        "semester": 3,
        "program_code": None,
        "result_sheet_ids": ids,
    }
    snapshot = ReviewSnapshot.objects.get(sheet_id=ids[0])
    row = snapshot.records[0]
    entry = row["evidence"][0]
    for changes in [
        {"evidence": [entry, {**entry, "exact_contribution": "0/1"}]},
        {"evidence": [{**entry, "raw_mark": "1"}]},
        {"total": "99"},
        {"allocation": "99"},
    ]:
        snapshot.records = [{**row, **changes}]
        snapshot.save(update_fields=["records"])
        response = client.post("/api/v1/announcements/", data, format="json")
        assert response.status_code == 409
    assert not Announcement.objects.exists()


def test_publish_semester_mapped_modules_for_every_student(monkeypatch: pytest.MonkeyPatch) -> None:
    data = sample()
    data["Students"].append(["S002", "Second student", ""])
    data["Modules"] = [["M1", "Mapped one", 1, "CST"], ["M2", "Mapped two", 1, "CST"]]
    data["T1 Enrollments"].append(["S002", "CST", 1, "002", ""])
    data["T1 Assignments"] = [["M1", "L001", "CST", ""], ["M2", "L001", "CST", ""]]
    period, ids = locked_classes(monkeypatch, data=data)
    admin = client_for(User.Role.ADMIN)
    url = "/api/v1/announcements/"
    body = {
        "academic_period_id": period,
        "semester": 1,
        "program_code": "CST",
        "result_sheet_ids": ids,
    }
    assert admin.post(url, body, format="json").status_code == 403
    affairs = client_for(User.Role.STUDENT_AFFAIRS)
    assert (
        affairs.post(url, {**body, "result_sheet_ids": ids[:-1]}, format="json").status_code == 409
    )
    result = affairs.post(url, body, format="json")
    assert result.status_code == 201, result.json()
    final = url + result.json()["id"] + "/"
    assert affairs.post(final + "publish/", {}, format="json").status_code == 200
    assert admin.get(final + "export/").status_code == 403
    for login in ("S001", "S002"):
        rows = actor(login).get("/api/v1/me/results/").json()["results"]
        assert {r["module_code"] for r in rows} == {"M1", "M2"}
    book = CalamineWorkbook.from_filelike(BytesIO(affairs.get(final + "export/").content))
    assert len(book.sheet_names) == 3
    rows = book.get_sheet_by_index(0).to_python()[4:]
    assert len(rows) == 2 and all(row.count("—") == 0 for row in rows)
    assert affairs.get(final + "export/?file_format=pdf").content.startswith(b"%PDF-")
