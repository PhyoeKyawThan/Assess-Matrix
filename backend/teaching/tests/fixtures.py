from typing import Any

from rest_framework.test import APIClient

from academics.test_catalog import client_for, curriculum_graph, submit
from accounts.models import User


def assigned_offering() -> tuple[APIClient, dict[str, Any], dict[str, Any]]:
    admin = client_for(User.Role.ADMIN)
    lecturer = client_for(User.Role.LECTURER)
    version, stage, module, _ = curriculum_graph(admin)
    assert (
        admin.patch(f"/api/v1/curricula/{version}/", {"is_frozen": True}, format="json").status_code
        == 200
    )
    year = submit(
        admin, "academic-years", name="2027", starts_on="2027-01-01", ends_on="2027-12-31"
    )
    period = submit(
        admin,
        "academic-periods",
        academic_year_id=year["id"],
        term=1,
        starts_at="2027-01-01T00:00:00Z",
        ends_at="2027-07-01T00:00:00Z",
    )
    section = submit(
        admin, "sections", academic_period_id=period["id"], curriculum_semester_id=stage, name="A"
    )
    offering = submit(
        admin,
        "module-offerings",
        academic_period_id=period["id"],
        module_id=module,
        section_ids=[section["id"]],
    )
    submit(
        admin,
        "teaching-assignments",
        module_offering_id=offering["id"],
        lecturer_id=str(User.objects.get(username=User.Role.LECTURER).pk),
    )
    return lecturer, offering, section
