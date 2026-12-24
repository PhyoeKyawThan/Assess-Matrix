import hashlib
import json
from decimal import Decimal, localcontext
from fractions import Fraction
from typing import Any
from uuid import UUID

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from academics.models import AcademicPeriod
from accounts.models import User
from assessments.models import AssessmentItem
from common.api import StateConflict
from enrollments.models import SemesterEnrollment
from notifications.inbox import notify
from teaching.models import LEGACY, ModuleEnrollment

from .models import Announcement, PublishedResult, ResultSheet, ReviewSnapshot


def decimal_value(value: Fraction) -> str:
    with localcontext() as context:
        context.prec = 38
        return format(Decimal(value.numerator) / Decimal(value.denominator), "f")


def module_evidence(
    snapshot: ReviewSnapshot, placements: dict[str, SemesterEnrollment]
) -> dict[str, Any]:
    offering = snapshot.sheet.module_offering
    if snapshot.plan.module_offering_id != offering.pk:
        raise StateConflict("The locked plan belongs to a different offering.")
    expected = {
        pk
        for pk, placement in placements.items()
        if offering.program_code == LEGACY
        or (placement.program_code, placement.section) == (offering.program_code, offering.section)
    }
    if offering.enrollment_mode == "ELECTIVE":
        expected.intersection_update(
            str(pk) for pk in offering.roster.values_list("semester_enrollment_id", flat=True)
        )
    if not expected:
        raise StateConflict("This sheet does not belong to the selected cohort.")
    roster = {str(row.pk): str(row.semester_enrollment_id) for row in offering.roster.all()}
    categories = list(snapshot.plan.categories.order_by("title", "pk"))
    items = {
        str(item.pk): item
        for item in AssessmentItem.objects.filter(category__assessment_plan=snapshot.plan)
    }
    records = []
    seen: set[str] = set()
    for row in snapshot.records:
        placement_id = roster.get(row["module_enrollment_id"])
        if placement_id is None:
            raise StateConflict("The locked snapshot references a missing roster entry.")
        if placement_id not in expected:
            if offering.program_code == LEGACY and placement_id not in placements:
                continue
            raise StateConflict("A locked row belongs to a different class.")
        placement = placements[placement_id]
        if (
            row.get("program_code", placement.program_code) != placement.program_code
            or row.get("section", placement.section) != placement.section
        ):
            raise StateConflict("The student placement differs from the locked record.")
        values = {str(category.pk): Fraction(0) for category in categories}
        try:
            evidence = row["evidence"]
            if (
                len(evidence) != len(items)
                or {entry["assessment_item_id"] for entry in evidence} != items.keys()
            ):
                raise StateConflict("Each locked assessment item must appear exactly once.")
            for entry in evidence:
                item = items[entry["assessment_item_id"]]
                contribution = Fraction(entry["exact_contribution"])
                raw = Fraction(entry["raw_mark"])
                maximum = Fraction(entry["raw_max_mark"])
                allocation = Fraction(entry["allocation"])
                if (
                    maximum != item.raw_max_mark
                    or allocation != item.allocated_mark
                    or not 0 <= raw <= maximum
                    or contribution != raw * allocation / maximum
                ):
                    raise StateConflict("The locked contribution differs from its source marks.")
                values[str(item.category_id)] += contribution
            exact_total = Fraction(row["exact_total"])
            if Fraction(row["allocation"]) != snapshot.plan.allocated_mark or Fraction(
                row["total"]
            ) != Fraction(decimal_value(exact_total)):
                raise StateConflict("The locked total or allocation is inconsistent.")
        except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
            raise StateConflict(
                "The locked snapshot contains incomplete assessment evidence."
            ) from exc
        if sum(values.values()) != exact_total:
            raise StateConflict("The locked assessment contributions do not match the total.")
        if placement_id in seen:
            raise StateConflict("A student occurs more than once in the locked snapshot.")
        seen.add(placement_id)
        records.append(
            {
                "placement_id": placement_id,
                "module_enrollment_id": row["module_enrollment_id"],
                "roll_number": row["roll_number"],
                "student_name": row["student_name"],
                "program_code": placement.program_code,
                "section": placement.section,
                "module_offering_id": str(offering.pk),
                "snapshot_id": str(snapshot.pk),
                "result_sheet_id": str(snapshot.sheet_id),
                "category_marks": [
                    decimal_value(values[str(category.pk)]) for category in categories
                ],
                "total": row["total"],
                "exact_total": row["exact_total"],
                "allocation": row["allocation"],
            }
        )
    if seen != expected:
        raise StateConflict("Every selected student must appear in each locked module snapshot.")
    return {
        "result_sheet_ids": [str(snapshot.sheet_id)],
        "module_id": str(offering.module_id),
        "code": offering.module.code,
        "title": offering.module.title,
        "allocation": format(snapshot.plan.allocated_mark, "f"),
        "categories": [
            {"title": category.title, "allocation": format(category.allocated_mark, "f")}
            for category in categories
        ],
        "records": sorted(
            records, key=lambda row: (row["program_code"], row["roll_number"], row["placement_id"])
        ),
    }


def coverage(placements: dict[str, Any]) -> dict[str, set[str]]:
    result: dict[str, set[str]] = {}
    for mid, pid in ModuleEnrollment.objects.filter(
        semester_enrollment_id__in=[UUID(key) for key in placements]
    ).values_list("module_offering__module_id", "semester_enrollment_id"):
        result.setdefault(str(mid), set()).add(str(pid))
    if {pk for ids in result.values() for pk in ids} != set(placements):
        raise StateConflict("Every student needs an enrolled module.")
    return result


@transaction.atomic
def prepare_announcement(
    actor: User,
    academic_period_id: UUID,
    semester: int,
    program_code: str | None,
    result_sheet_ids: list[UUID],
) -> tuple[Announcement, bool]:
    period = get_object_or_404(AcademicPeriod.objects.select_for_update(), pk=academic_period_id)
    selection = sorted(str(sheet_id) for sheet_id in result_sheet_ids)
    key = hashlib.sha256(
        json.dumps([str(period.pk), semester, program_code, selection]).encode()
    ).hexdigest()
    existing = Announcement.objects.filter(selection_key=key).first()
    if existing:
        return existing, False
    sheets = list(
        ResultSheet.objects.filter(pk__in=result_sheet_ids)
        .select_related("module_offering__module")
        .order_by("module_offering__module__code", "pk")
    )
    if len(sheets) != len(selection) or any(
        sheet.status != ResultSheet.State.LOCKED
        or sheet.module_offering.academic_period_id != period.pk
        or sheet.module_offering.module.semester != semester
        for sheet in sheets
    ):
        raise StateConflict("Select locked result sheets from the same academic term and semester.")
    cohort = SemesterEnrollment.objects.filter(academic_period=period, semester=semester)
    if program_code:
        cohort = cohort.filter(program_code=program_code)
    placements = {str(row.pk): row for row in cohort}
    if not placements:
        raise StateConflict("The selected cohort has no student placements.")
    grouped: dict[str, dict[str, Any]] = {}
    for sheet in sheets:
        snapshot = (
            sheet.snapshots.select_related("plan", "sheet__module_offering__module")
            .order_by("-sheet_revision")
            .first()
        )
        if snapshot is None:
            raise StateConflict("A selected locked result sheet has no verified snapshot.")
        part = module_evidence(snapshot, placements)
        group = grouped.get(part["module_id"])
        if group is None:
            grouped[part["module_id"]] = part
        else:
            if (
                group["categories"] != part["categories"]
                or group["allocation"] != part["allocation"]
            ):
                raise StateConflict(
                    "The selected classes have different assessment categories or allocations."
                )
            group["records"].extend(part["records"])
            group["result_sheet_ids"].extend(part["result_sheet_ids"])
    modules = list(grouped.values())
    expected_rosters = coverage(placements)
    if set(expected_rosters) != {m["module_id"] for m in modules}:
        raise StateConflict("Include every enrolled module in this cohort.")
    for module in modules:
        covered = [row["placement_id"] for row in module["records"]]
        if (
            len(covered) != len(set(covered))
            or set(covered) != expected_rosters[module["module_id"]]
        ):
            raise StateConflict(
                "Select exactly one locked result for every student in each module."
            )
        module["records"].sort(
            key=lambda row: (
                row["program_code"],
                row["section"],
                row["roll_number"],
                row["placement_id"],
            )
        )
    roster_ids = [row["module_enrollment_id"] for module in modules for row in module["records"]]
    if PublishedResult.objects.filter(module_enrollment_id__in=roster_ids).exists():
        raise StateConflict("Some selected student results are already published.")
    return Announcement.objects.create(
        academic_period=period,
        semester=semester,
        program_code=program_code or "",
        selection_key=key,
        created_by=actor,
        report={
            "version": 2,
            "period_label": str(period),
            "modules": modules,
            "student_count": len(placements),
        },
    ), True


@transaction.atomic
def publish_announcement(announcement: Announcement, actor: User) -> Announcement:
    AcademicPeriod.objects.select_for_update().get(pk=announcement.academic_period_id)
    announcement = Announcement.objects.select_for_update().get(pk=announcement.pk)
    if announcement.published_at:
        return announcement
    modules = announcement.report["modules"]
    cohort = SemesterEnrollment.objects.filter(
        academic_period_id=announcement.academic_period_id, semester=announcement.semester
    )
    if announcement.program_code:
        cohort = cohort.filter(program_code=announcement.program_code)
    current = {str(p.pk): (p.program_code, p.section) for p in cohort}
    expected_rosters = coverage(current)
    if set(expected_rosters) != {m["module_id"] for m in modules}:
        raise StateConflict("The cohort changed after preparation.")
    for module in modules:
        records = module["records"]
        frozen = {r["placement_id"]: (r["program_code"], r.get("section", "")) for r in records}
        if (
            {k: current[k] for k in expected_rosters[module["module_id"]]} != frozen
            or len(records) != len(frozen)
            or len(current) != announcement.report["student_count"]
        ):
            raise StateConflict(
                "The cohort changed after preparation. Reconcile the locked results first."
            )
    roster_ids = [row["module_enrollment_id"] for module in modules for row in module["records"]]
    if PublishedResult.objects.filter(module_enrollment_id__in=roster_ids).exists():
        raise StateConflict("Some selected student results are already published.")
    recipients = ModuleEnrollment.objects.filter(pk__in=roster_ids).values_list(
        "semester_enrollment__student_id", flat=True
    )
    published = timezone.now()
    results = []
    for module in modules:
        for row in module["records"]:
            results.append(
                PublishedResult(
                    announcement=announcement,
                    module_enrollment_id=row["module_enrollment_id"],
                    record={
                        "module_offering_id": row.get("module_offering_id")
                        or module["module_offering_id"],
                        "section": row.get("section", ""),
                        "module_code": module["code"],
                        "module_title": module["title"],
                        "program_code": row["program_code"],
                        "total": row["total"],
                        "allocation": row["allocation"],
                        "exact_total": row["exact_total"],
                    },
                )
            )
    PublishedResult.objects.bulk_create(results)
    announcement.published_at = published
    announcement.published_by = actor
    announcement.save(update_fields=["published_at", "published_by"])
    notify(
        recipients,
        f"publication:{announcement.pk}",
        "Assessment results published",
        f"{announcement.report['period_label']} · Semester {announcement.semester}",
    )
    return announcement
