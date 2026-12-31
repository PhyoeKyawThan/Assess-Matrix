"""Direct-mark evidence is rechecked at every review boundary and frozen at lock."""
from collections import defaultdict
from decimal import Decimal

from academics.models import ModuleEnrollment, ModuleOffering, TermCurriculumModule, TermPlacement
from assessments.common import decimal_text, request_digest
from assessments.models import AssessmentPlan
from core.errors import Conflict
from marking.models import StudentMark
from results.models import PublicationEntry, ResultSheet, ResultSnapshot


def require_open(offering_id):
    if ResultSheet.objects.filter(module_offering_id=offering_id, state__in=["submitted", "verified", "locked"]).exists():
        raise Conflict("review_protected", "This offering is under review or locked.")


def ensure(condition, detail):
    if not condition:
        raise Conflict("result_incomplete", detail)


def expected_roster(offering):
    semester = offering.curriculum_module.program_semester
    return TermPlacement.objects.filter(
        term_id=offering.term_id, program_id=semester.program_id, semester_number=semester.semester_number,
        section_code=offering.section_code, state="active",
    )


def evidence_for(offering):
    mapping = offering.curriculum_module
    plan = AssessmentPlan.objects.filter(term=offering.term, curriculum_module=mapping, state="active").first()
    ensure(plan, "An active assessment plan is required.")
    categories = {c.pk: c for c in plan.categories.select_related("assessment_category")}
    ensure(sum(c.allocated_marks for c in categories.values()) == plan.total_mark, "Category allocations are incomplete.")
    items = list(offering.assessment_items.exclude(state="cancelled").order_by("item_code"))
    totals: defaultdict[int, Decimal] = defaultdict(Decimal)
    for item in items:
        ensure(item.assessment_plan_id == plan.pk and item.plan_category_id in categories and
               item.state in {"published", "closed"}, "Resolve draft items and inconsistent plans before submission.")
        totals[item.plan_category_id] += item.distributed_mark
    ensure(all(totals[c.pk] == c.allocated_marks for c in categories.values()), "Item allocations are incomplete.")
    members = list(ModuleEnrollment.objects.filter(module_offering=offering, membership_state="active")
                   .select_related("term_placement__student__user").order_by("pk"))
    expected = set(expected_roster(offering).values_list("pk", flat=True))
    ensure(members and {e.term_placement_id for e in members} == expected, "Reconcile the section roster before review.")
    marks = {(m.enrollment_id, m.item_id): m for m in StudentMark.objects.filter(
        enrollment__module_offering=offering, enrollment__membership_state="active")}
    evidence = []
    for member in members:
        placement = member.term_placement
        grades, total = [], Decimal(0)
        for item in items:
            mark = marks.get((member.pk, item.pk))
            if mark is None:
                raise Conflict("result_incomplete", "A required mark is missing.")
            ensure(mark.grading_state in {"graded", "late"} and mark.total_mark is not None and
                   0 <= mark.total_mark <= item.distributed_mark, "Every item needs a resolved direct mark.")
            total += mark.total_mark
            grades.append({"code": item.item_code, "name": item.item_name,
                           "category": categories[item.plan_category_id].assessment_category.code,
                           "allocated": decimal_text(item.distributed_mark), "obtained": decimal_text(mark.total_mark),
                           "state": mark.grading_state, "mark_id": mark.pk, "revision": mark.revision})
        evidence.append({
            "enrollment_id": member.pk, "student_id": placement.student_id, "roll": placement.roll_number,
            "name": placement.student.user.display_name, "term": offering.term.term_number,
            "academic_year": offering.term.academic_year.label, "section": placement.section_code,
            "program": mapping.program_semester.program.code, "semester": placement.semester_number,
            "module": mapping.module.code, "module_name": mapping.module.name,
            "items": grades, "obtained": decimal_text(total), "allocated": decimal_text(plan.total_mark),
        })
    return evidence


def manifest(term, scope, scope_id, sheet_ids):
    ensure(len(sheet_ids) == len(set(sheet_ids)), "Duplicate result sheets.")
    offers = ModuleOffering.objects.filter(term=term, state="active")
    if scope == "module_offering":
        offers = offers.filter(pk=scope_id)
    elif scope == "program_semester":
        offers = offers.filter(curriculum_module__program_semester_id=scope_id)
    elif scope_id != term.pk:
        raise Conflict("scope_mismatch", "The scope must match the term.")
    offers = {o.pk: o for o in offers.select_related("curriculum_module__program_semester")}
    sheets = list(ResultSheet.objects.filter(pk__in=sheet_ids, state="locked").order_by("pk"))
    ensure(sheets and len(sheets) == len(sheet_ids) and {s.module_offering_id for s in sheets} == offers.keys(),
           "Select exactly the locked result sheets for the full requested scope.")
    if scope != "module_offering":
        # Missing offerings must not disappear from the coverage check.
        links = TermCurriculumModule.objects.filter(
            term_program_semester__term_program__term=term, term_program_semester__term_program__is_active=True,
            term_program_semester__is_active=True, is_active=True,
        )
        if scope == "program_semester":
            links = links.filter(curriculum_module__program_semester_id=scope_id)
        cohorts = defaultdict(set)
        for program, semester, section in term.placements.filter(state="active").values_list(
                "program_id", "semester_number", "section_code"):
            cohorts[program, semester].add(section)
        if scope == "term":
            mapped_cohorts = set(links.values_list("curriculum_module__program_semester__program_id",
                                                 "curriculum_module__program_semester__semester_number"))
            ensure(cohorts.keys() <= mapped_cohorts, "A term cohort has no active curriculum.")
        required = {(mapping, section) for mapping, program, semester in links.values_list(
            "curriculum_module_id", "curriculum_module__program_semester__program_id",
            "curriculum_module__program_semester__semester_number") for section in cohorts[program, semester]}
        ensure(required == {(o.curriculum_module_id, o.section_code) for o in offers.values()},
               "Curriculum and section coverage do not match.")
    snapshots = list(ResultSnapshot.objects.filter(result_sheet__in=sheets).order_by("result_sheet_id", "module_enrollment_id"))
    ensure(not PublicationEntry.objects.filter(snapshot__in=snapshots).exists(), "A result is already published.")
    by_sheet = defaultdict(list)
    shapes: dict[int, list[tuple]] = {}
    for row in snapshots:
        data = row.evidence
        ensure(request_digest(data) == row.evidence_digest and row.module_enrollment_id == data["enrollment_id"]
               and row.student_id == data["student_id"], "Snapshot evidence changed.")
        by_sheet[row.result_sheet_id].append(data)
    for sheet in sheets:
        offer = offers[sheet.module_offering_id]
        frozen = by_sheet[sheet.pk]
        ensure(frozen and request_digest(frozen) == sheet.review_digest, "Locked evidence is incomplete.")
        ensure({d["student_id"] for d in frozen} == set(expected_roster(offer).values_list("student_id", flat=True)),
               "Roster changed after lock.")
        ensure({d["enrollment_id"] for d in frozen} == set(
            offer.enrollments.filter(membership_state="active").values_list("pk", flat=True)
        ), "Enrollment changed after lock.")
        shape = [(g["code"], g["name"], g["category"], g["allocated"]) for g in frozen[0]["items"]]
        ensure(shapes.setdefault(offer.curriculum_module_id, shape) == shape, "Section assessment structures differ.")
    return snapshots, request_digest([(r.pk, r.evidence_digest) for r in snapshots])
