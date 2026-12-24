from typing import Any

from rest_framework.test import APIClient

from academics.test_catalog import client_for, submit
from accounts.models import User


def assigned_offering() -> tuple[APIClient, dict[str, Any], dict[str, Any]]:
    admin = client_for(User.Role.ADMIN)
    lecturer = client_for(User.Role.LECTURER)
    module = submit(
        admin,
        "modules",
        code="SYN-CST-01",
        title="Synthetic common module",
        semester=1,
        program_codes=["CST"],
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
    assignment = submit(
        admin,
        f"academic-periods/{period['id']}/module-assignments",
        module_id=module["id"],
        program_code="CST",
        section="",
        lecturer_ids=[str(User.objects.get(username=User.Role.LECTURER).pk)],
    )
    offering = {"id": assignment["module_offering_id"]}
    return lecturer, offering, {"academic_period_id": period["id"], "academic_year_id": year["id"]}
