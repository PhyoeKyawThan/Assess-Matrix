import pytest

from academics.models import AcademicPeriod
from academics.test_catalog import client_for, validate_response
from academics.tests.test_cohort_import import groups
from academics.tests.test_workbook import fixture_file
from academics.tests.test_workbook_year import apply
from accounts.models import User
from assessments.models import AssessmentPlan
from results.models import ResultSheet
from teaching.models import ModuleOffering, TeachingAssignment

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("protection", ["plan", "result"])
def test_selection_filters_pagination_and_assignment_guards(protection: str) -> None:
    admin = client_for(User.Role.ADMIN)
    apply(admin, fixture_file(groups()), 1)
    period = AcademicPeriod.objects.get()
    url = f"/api/v1/academic-periods/{period.pk}/module-assignments/"
    rows = admin.get(url, {"semester": 3, "section": " a ", "page_size": 1}).json()
    validate_response("/academic-periods/{id}/module-assignments/", rows)
    assert rows["count"] == 2 and rows["results"][0]["section"] == "A"
    assert admin.get(url, {"section": ""}).json()["count"] == 2
    assert admin.get(url, {"program_code": "CS"}).json()["count"] == 4
    assert admin.get(url, {"section": "C", "program_code": "CS"}).json()["count"] == 2
    offering = ModuleOffering.objects.get(module__code="M1", section="A")
    first = offering.teachers.get()
    other = User.objects.get(username="L2")
    new = {"lecturer_id": str(other.pk)}
    data = {**new, "module_id": str(offering.module_id)}
    assert admin.post(url, data, format="json").status_code == 400
    data.update(program_code="CS", section="a")
    if protection == "plan":
        AssessmentPlan.objects.create(module_offering=offering, allocated_mark=30)
    else:
        ResultSheet.objects.create(module_offering=offering)
    assert admin.post(url, data, format="json").status_code == 409
    assert (
        admin.patch(f"/api/v1/teaching-assignments/{first.pk}/", new, format="json").status_code
        == 409
    )
    first.refresh_from_db()
    assert first.lecturer.username == "L1"
    data["lecturer_id"] = str(first.lecturer_id)
    assert admin.post(url, data, format="json").status_code == 200
    data["section"] = "B"
    response = admin.post(url, data, format="json")
    validate_response("/academic-periods/{id}/module-assignments/", response.json(), "post")
    assert response.json()["module_offering_id"] != str(offering.pk)
    assert TeachingAssignment.objects.filter(lecturer=first.lecturer).count() == 3


def test_staff_assignment_creates_offering_for_empty_section() -> None:
    client = client_for(User.Role.ADMIN)
    apply(client, fixture_file(groups()), 1)
    period = AcademicPeriod.objects.get()
    module = ModuleOffering.objects.filter(module__code="M1").first().module
    lecturer = User.objects.get(username="L1")
    created = client.post(
        f"/api/v1/academic-periods/{period.pk}/module-assignments/",
        {
            "module_id": str(module.pk),
            "program_code": "CS",
            "section": "C",
            "lecturer_ids": [str(lecturer.pk)],
        },
        format="json",
    )
    assert created.status_code == 200, created.json()
    rows = client.get(
        f"/api/v1/academic-periods/{period.pk}/module-assignments/", {"program_code": "CS"}
    ).json()["results"]
    pending = [r for r in rows if r["module_offering_id"] == created.json()["module_offering_id"]]
    assert len(pending) == 1
    assert pending[0]["section"] == "C"
    assert pending[0]["lecturer_id"] == str(lecturer.pk)


def test_replace_team_and_reject_implicit_removal() -> None:
    admin = client_for(User.Role.ADMIN)
    apply(admin, fixture_file(groups()), 1)
    offering = ModuleOffering.objects.get(module__code="M1", section="A")
    url = f"/api/v1/academic-periods/{offering.academic_period_id}/module-assignments/"
    ids = [str(u.pk) for u in User.objects.filter(role="LECTURER")]
    scope = {"module_id": str(offering.module_id), "program_code": "CS", "section": "A"}

    def team(values: list[str]):
        return admin.post(url, {**scope, "lecturer_ids": values}, format="json")

    assert team(ids + ids).status_code == 400
    response = team(ids)
    validate_response("/academic-periods/{id}/module-assignments/", response.json(), "post")
    assert set(response.json()["lecturer_ids"]) == set(ids)
    assert team(ids[::-1]).status_code == 200
    assert admin.post(url, {**scope, "lecturer_id": ids[0]}, format="json").status_code == 400
    assert offering.teachers.count() == 2
    assert team(ids[:1]).status_code == 200
    assert str(offering.teachers.get().lecturer_id) == ids[0]
