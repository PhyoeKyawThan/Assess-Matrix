"""Build a read-only import plan. Only confirmation persists the staged objects."""

import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from django.db.models import Model, Q, QuerySet
from django.db.models.functions import Lower
from rest_framework.exceptions import ValidationError

from academics.models import AcademicPeriod, AcademicYear
from accounts.models import User
from accounts.serializers import split_account_name
from analytics.models import PerformanceTarget
from assessments.models import AssessmentPlan
from curriculum.models import Module, Program
from enrollments.models import ProgramEnrollment, SemesterEnrollment
from results.models import ResultSheet
from results.services import FROZEN_STATES
from teaching.cohorts import MIXED, PROTECTED, RECONCILE, offering_program
from teaching.models import LEGACY, ModuleEnrollment, ModuleOffering, TeachingAssignment

from .reader import Row, Workbook
from .schema import CALENDAR

# Bound the product of semester placements and modules as well as the input size.
MAX_ROSTER_ROWS = 50000
type Cohort = tuple[int, str, str]
type Delivery = tuple[UUID, str, str]


@dataclass
class Plan:
    book: Workbook
    lock: bool = False
    moves: dict[UUID, Row] = field(default_factory=dict)
    period: AcademicPeriod | None = None
    counts: dict[str, dict[str, int]] = field(default_factory=dict)
    changes: list[dict[str, Any]] = field(default_factory=list)
    additions: dict[type[Model], list[Any]] = field(default_factory=lambda: defaultdict(list))
    updates: dict[type[Model], list[Any]] = field(default_factory=lambda: defaultdict(list))
    existing: set[str] = field(default_factory=set)

    def query[M: Model](self, query: QuerySet[M]) -> QuerySet[M]:
        return query.select_for_update() if self.lock else query

    def count(self, resource: str, kind: str) -> None:
        totals = self.counts.setdefault(resource, {"created": 0, "updated": 0, "skipped": 0})
        totals[kind] += 1

    def add[M: Model](self, resource: str, obj: M) -> M:
        self.additions[type(obj)].append(obj)
        self.count(resource, "created")
        return obj

    def skip(self, resource: str, obj: Model) -> None:
        self.existing.add(str(obj.pk))
        self.count(resource, "skipped")

    def change(
        self, resource: str, obj: Model, row: Row, key: str, column: str, before: str, after: str
    ) -> None:
        self.existing.add(str(obj.pk))
        if not self.updates[type(obj)] or self.updates[type(obj)][-1] is not obj:
            self.updates[type(obj)].append(obj)
            self.count(resource, "updated")
        self.changes.append(
            {
                "sheet": row.sheet,
                "row": row.number,
                "field": column,
                "key": key,
                "before": before,
                "after": after,
            }
        )

    def report(self) -> dict[str, Any]:
        return {
            "academic_year": self.book.year,
            "term": self.book.term,
            "summary": [
                {"resource": name, **counts} for name, counts in sorted(self.counts.items())
            ],
            "changes": self.changes,
            "issues": self.book.issues,
        }

    def fingerprint(self) -> str:
        state = {**self.report(), "existing": sorted(self.existing)}
        return hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()


def calendar(plan: Plan) -> AcademicPeriod | None:
    book = plan.book
    row = book.rows[CALENDAR][0]
    year = plan.query(AcademicYear.objects.filter(name=book.year)).first()
    if year is None:
        year = plan.add(
            "years", AcademicYear(name=book.year, starts_on=book.first, ends_on=book.last)
        )
    elif (year.name, year.starts_on, year.ends_on) != (book.year, book.first, book.last):
        book.error(row, "academic_year", "The existing year has different dates or spelling.")
        return None
    else:
        plan.skip("years", year)
    # An overlapping period, even in a differently named year, would make
    # teaching.services.current_academic_period ambiguous.
    other_year = AcademicPeriod.objects.exclude(academic_year=year).filter(
        starts_at__lt=book.end, ends_at__gt=book.start
    )
    if plan.query(other_year).exists():
        book.error(row, "academic_year", "This term overlaps a term in another academic year.")
        return None
    periods = plan.query(AcademicPeriod.objects.filter(academic_year=year))
    selected = None
    for period in periods:
        if period.term == book.term:
            if (period.starts_at, period.ends_at) != (book.start, book.end):
                book.error(row, f"t{book.term}_starts_at", "Dates differ from the existing term.")
                return None
            selected = period
        elif (book.term == 1 and book.end > period.starts_at) or (
            book.term == 2 and book.start < period.ends_at
        ):
            book.error(row, f"t{book.term}_starts_at", "Dates conflict with the other saved term.")
            return None
    if selected is not None:
        plan.skip("terms", selected)
        return selected
    return plan.add(
        "terms",
        AcademicPeriod(academic_year=year, term=book.term, starts_at=book.start, ends_at=book.end),
    )


def accounts(plan: Plan) -> dict[str, User]:
    book = plan.book
    definitions = [
        ("Students", "student_id", User.Role.STUDENT, book.enrollments),
        ("Lecturers", "lecturer_id", User.Role.LECTURER, book.assignments),
    ]
    logins = {
        row[key].lower()
        for sheet, key, _, refs in definitions
        for row in [*book.rows[sheet], *refs]
    }
    emails = {
        row["email"].lower()
        for sheet, _, _, _ in definitions
        for row in book.rows[sheet]
        if row["email"]
    }
    users: list[User] = list(
        plan.query(
            User.objects.alias(login=Lower("username"), mail=Lower("email"))
            .filter(Q(login__in=logins) | Q(mail__in=emails))
            .order_by("pk")
        )
    )
    by_login: dict[str, list[User]] = defaultdict(list)
    email_owners: dict[str, set[str]] = defaultdict(set)
    for user in users:
        by_login[user.username.casefold()].append(user)
        email_owners[user.email.casefold()].add(user.username)
    resolved: dict[str, User] = {}
    for sheet, key, role, refs in definitions:
        resource = sheet.lower()
        for row in book.rows[sheet]:
            username, email = row[key], row["email"]
            matches = by_login[username.casefold()]
            if email and email_owners[email.casefold()] - {username}:
                book.error(row, "email", "This address belongs to another account.")
                continue
            first, last = split_account_name(row["full_name"])
            if not matches:
                user = User(
                    username=username, role=role, email=email, first_name=first, last_name=last
                )
                user.set_unusable_password()
                plan.add(resource, user)
            else:
                user = matches[0]
                if (
                    len(matches) != 1
                    or user.username != username
                    or user.role != role
                    or not user.is_active
                    or user.is_staff
                    or user.is_superuser
                ):
                    book.error(
                        row, key, "Use the exact login ID of an active account of this role."
                    )
                    continue
                if email and user.email.casefold() != email.casefold():
                    book.error(row, "email", "Edit an existing account email in Users.")
                    continue
                name = " ".join(row["full_name"].split())
                if user.get_full_name() != name:
                    plan.change(
                        resource, user, row, username, "full_name", user.get_full_name(), name
                    )
                    user.first_name, user.last_name = first, last
                else:
                    plan.skip(resource, user)
            resolved[username] = user
        for row in refs:
            username = row[key]
            if username in resolved and resolved[username].role == role:
                continue
            matches = by_login[username.casefold()]
            if (
                len(matches) == 1
                and matches[0].username == username
                and matches[0].role == role
                and matches[0].is_active
                and not matches[0].is_staff
                and not matches[0].is_superuser
            ):
                resolved[username] = matches[0]
                plan.existing.add(str(matches[0].pk))
            else:
                book.error(row, key, f"Enter this ID on {sheet} or use an existing active login.")
    return resolved


def catalog(plan: Plan) -> dict[str, Module]:
    book = plan.book
    codes = {r["module_code"] for r in [*book.rows["Modules"], *book.assignments]}
    semesters = {r.semester for r in book.enrollments}
    query = Module.objects.filter(Q(code__in=codes) | Q(semester__in=semesters)).order_by("pk")
    modules = {module.code: module for module in plan.query(query)}
    for row in book.rows["Modules"]:
        code = row["module_code"]
        if code not in modules:
            modules[code] = plan.add(
                "modules", Module(code=code, title=row["title"], semester=row.semester)
            )
        elif (modules[code].title, modules[code].semester) != (row["title"], row.semester):
            book.error(
                row, "module_code", "This code has a different title or semester in Modules."
            )
        else:
            plan.skip("modules", modules[code])
    for row in book.assignments:
        if row["module_code"] not in modules:
            book.error(row, "module_code", "Enter this code on Modules or use an existing module.")
    available = {module.semester for module in modules.values()}
    for row in book.enrollments:
        if row.semester not in available:
            book.error(row, "semester", "Add at least one module for this semester.")
    return modules


def placements(
    plan: Plan, period: AcademicPeriod, users: dict[str, User], frozen: set[Cohort]
) -> list[SemesterEnrollment]:
    book = plan.book
    current = list(plan.query(SemesterEnrollment.objects.filter(academic_period=period)))
    by_student = {item.student_id: item for item in current}
    by_roll = {
        (item.program_code, item.semester, item.roll_number.casefold()): item.student_id
        for item in current
    }
    programs = {program.code: program for program in plan.query(Program.objects.all())}
    histories = {
        (item.student_id, item.program_id): item
        for item in plan.query(
            ProgramEnrollment.objects.filter(
                student_id__in=[u.pk for u in users.values() if not u._state.adding]
            )
        )
    }
    for row in book.enrollments:
        student = users[row["student_id"]]
        code, semester, roll = row["program_code"], row.semester, row["roll_number"]
        existing = by_student.get(student.pk)
        if by_roll.get((code, semester, roll.casefold()), student.pk) != student.pk:
            book.error(row, "roll_number", "Another student already holds this cohort roll number.")
            continue
        if existing:
            if (existing.program_code, existing.semester) != (code, semester):
                book.error(
                    row, "student_id", "A placement already exists in another program or semester."
                )
                continue
            section = row["section"]
            if row.legacy and existing.section:
                book.error(row, "section", "Use the current template to confirm the named section.")
                continue
            if existing.roll_number == roll and existing.section == section:
                plan.skip("enrollments", existing)
                continue
            if (semester, code, existing.section) in frozen or (semester, code, section) in frozen:
                book.error(
                    row,
                    "section" if existing.section != section else "roll_number",
                    "Submitted, verified or locked results protect this class.",
                )
                continue
            if existing.section != section:
                plan.moves[existing.pk] = row
                plan.change(
                    "enrollments",
                    existing,
                    row,
                    student.username,
                    "section",
                    existing.section,
                    section,
                )
                existing.section = section
            if existing.roll_number != roll:
                plan.change(
                    "enrollments",
                    existing,
                    row,
                    student.username,
                    "roll_number",
                    existing.roll_number,
                    roll,
                )
                existing.roll_number = roll
            continue
        if (semester, code, row["section"]) in frozen:
            book.error(row, "semester", "This class has a frozen roster.")
            continue
        if code not in programs:
            programs[code] = plan.add("programs", Program(code=code, name=code))
        program = programs[code]
        history = histories.get((student.pk, program.pk))
        if history is None:
            history = plan.add(
                "program_enrollments", ProgramEnrollment(student=student, program=program)
            )
        current.append(
            plan.add(
                "enrollments",
                SemesterEnrollment(
                    program_enrollment=history,
                    student=student,
                    academic_period=period,
                    program_code=code,
                    semester=semester,
                    roll_number=roll,
                    section=row["section"],
                ),
            )
        )
    return current


def delivery(
    plan: Plan, period: AcademicPeriod, users: dict[str, User], modules: dict[str, Module]
) -> None:
    book = plan.book
    anchor = book.rows[CALENDAR][0]
    offerings: dict[Delivery, ModuleOffering] = {
        (o.module_id, o.program_code, o.section): o
        for o in plan.query(
            ModuleOffering.objects.filter(academic_period=period)
            .select_related("module")
            .order_by("pk")
        )
    }
    saved = [o.pk for o in offerings.values()]
    results = {
        s.module_offering_id: s.status
        for s in plan.query(ResultSheet.objects.filter(module_offering_id__in=saved))
    }
    protected = set(results) | set(
        plan.query(AssessmentPlan.objects.filter(module_offering_id__in=saved)).values_list(
            "module_offering_id", flat=True
        )
    )
    assigned = {
        a.module_offering_id: a
        for a in plan.query(
            TeachingAssignment.objects.filter(module_offering_id__in=saved).select_related(
                "lecturer"
            )
        )
    }
    frozen = {
        (o.module.semester, o.program_code, o.section)
        for o in offerings.values()
        if results.get(o.pk) in FROZEN_STATES
    }
    cohorts: dict[Cohort, list[SemesterEnrollment]] = defaultdict(list)
    groups: dict[int, set[tuple[str, str]]] = defaultdict(set)
    for placement in placements(plan, period, users, frozen):
        cohorts[placement.semester, placement.program_code, placement.section].append(placement)
        groups[placement.semester].add((placement.program_code, placement.section))
    for o in offerings.values():
        if o.program_code != LEGACY and (o.pk in assigned or o.pk in protected):
            groups[o.module.semester].add((o.program_code, o.section))
    assignments: dict[Delivery, Row] = {}
    for row in book.assignments:
        module = modules[row["module_code"]]
        semester = module.semester
        if row.legacy:
            choices = groups[semester] or ({("CST", "")} if semester <= 2 else set())
            if len(choices) != 1 or any(section for _, section in choices):
                book.error(
                    row,
                    "program_code",
                    "Ambiguous old assignment. Use the new template with program and section.",
                )
                continue
            program, section = next(iter(choices))
        else:
            section = row["section"]
            try:
                program = offering_program(semester, row["program_code"])
            except ValidationError:
                book.error(
                    row, "program_code", "Choose a valid program for this module's semester."
                )
                continue
        groups[semester].add((program, section))
        assignments[module.pk, program, section] = row

    # Check the combined state, including students and assignments omitted from the file.
    mixed = {
        (semester, program)
        for semester, values in groups.items()
        for program, section in values
        if section and (program, "") in values
    }
    for row in book.enrollments:
        if (row.semester, row["program_code"]) in mixed:
            book.error(row, "section", MIXED)
    for (_, program, _), row in assignments.items():
        if (modules[row["module_code"]].semester, program) in mixed:
            book.error(row, "section", MIXED)
    if mixed and not book.issues:
        book.error(anchor, "section", MIXED)

    # Bound the join before constructing a module/section pair for every class.
    modules_by_semester: dict[int, list[UUID]] = defaultdict(list)
    for module in modules.values():
        modules_by_semester[module.semester].append(module.pk)
    size = sum(
        len(placements) * len(modules_by_semester[stage])
        for (stage, _, _), placements in cohorts.items()
    )
    if size > MAX_ROSTER_ROWS:
        book.error(
            anchor,
            "academic_year",
            "Process fewer semesters together. This import exceeds 50,000 roster links.",
        )
        return
    targets = set(assignments)
    for (stage, program, section), members in cohorts.items():
        module_ids = modules_by_semester[stage]
        targets.update((mid, program, section) for mid in module_ids)
        if module_ids:
            # Revalidate the actual roster even if a swap leaves every count unchanged.
            plan.existing.update(
                f"{p.pk}:{stage}:{program}:{section}" for p in members if not p._state.adding
            )
    by_id = {module.pk: module for module in modules.values()}
    # Include the resolved cohort in the token even if the counts stay unchanged.
    for key in sorted(targets, key=lambda k: (by_id[k[0]].code, k[1], k[2])):
        mid, program, section = key
        module = by_id[mid]
        if (mid, LEGACY, "") in offerings:
            book.error(assignments.get(key, anchor), "module_code", RECONCILE)
            continue
        plan.existing.add(f"{module.code}:{module.semester}:{program}:{section}")
        if not module._state.adding:
            plan.existing.add(str(module.pk))
        if key not in offerings:
            offerings[key] = plan.add(
                "offerings",
                ModuleOffering(
                    academic_period=period, module=module, program_code=program, section=section
                ),
            )
        else:
            plan.skip("offerings", offerings[key])
        offering = offerings[key]
        if key not in assignments:
            continue
        row = assignments[key]
        lecturer = users[row["lecturer_id"]]
        previous = assigned.get(offering.pk)
        if previous and previous.lecturer_id == lecturer.pk:
            plan.skip("assignments", previous)
        elif offering.pk in protected:
            book.error(row, "lecturer_id", PROTECTED)
        elif previous:
            plan.change(
                "assignments",
                previous,
                row,
                f"{module.code} · {program} {section}".strip(),
                "lecturer_id",
                previous.lecturer.username,
                lecturer.username,
            )
            previous.lecturer = lecturer
        else:
            plan.add("assignments", TeachingAssignment(module_offering=offering, lecturer=lecturer))
    if any(key not in offerings for key in targets):
        return
    selected_ids = {offerings[key].pk for key in targets if not offerings[key]._state.adding}
    roster = {}
    protected_students = set(
        plan.query(
            PerformanceTarget.objects.filter(
                module_offering_id__in=saved,
                student_id__in=[
                    p.student_id for c in cohorts.values() for p in c if p.pk in plan.moves
                ],
            )
        ).values_list("student_id", flat=True)
    )
    entries = ModuleEnrollment.objects.filter(
        Q(module_offering_id__in=selected_ids) | Q(semester_enrollment_id__in=plan.moves)
    ).select_related("module_offering")
    for entry in plan.query(entries):
        pair = (entry.module_offering.module_id, entry.semester_enrollment_id)
        if pair in roster:
            book.error(
                anchor, "section", "More than one roster link exists for this student and module."
            )
            return
        roster[pair] = entry
    for key in targets:
        offering = offerings[key]
        for placement in cohorts[offering.module.semester, offering.program_code, offering.section]:
            prior = roster.get((offering.module_id, placement.pk))
            if prior and prior.module_offering_id == offering.pk:
                plan.skip("rosters", prior)
            elif results.get(offering.pk) in FROZEN_STATES:
                book.error(anchor, "academic_year", f"The {offering.module.code} roster is frozen.")
                break
            elif placement.pk in plan.moves and (
                offering.pk in protected or placement.student_id in protected_students
            ):
                book.error(
                    plan.moves[placement.pk],
                    "section",
                    "Assessment work, results or a performance target protect this placement.",
                )
            elif prior:
                if (
                    placement.pk not in plan.moves
                    or prior.module_offering_id in protected
                    or prior.module_offering.program_code == LEGACY
                ):
                    book.error(
                        plan.moves.get(placement.pk, anchor),
                        "section",
                        "Reconcile this student's protected or mismatched roster first.",
                    )
                    continue
                plan.existing.add(
                    f"{prior.pk}:{prior.module_offering_id}:{offering.module.code}:{placement.section}"
                )
                prior.module_offering = offering
                plan.updates[ModuleEnrollment].append(prior)
                plan.count("rosters", "updated")
            else:
                if not placement._state.adding:
                    plan.existing.add(str(placement.pk))
                plan.add(
                    "rosters",
                    ModuleEnrollment(module_offering=offering, semester_enrollment=placement),
                )


def build_plan(book: Workbook, *, lock: bool = False) -> Plan:
    plan = Plan(book, lock)
    if book.issues:
        return plan
    plan.period = calendar(plan)
    users = accounts(plan)
    modules = catalog(plan)
    if plan.period and not book.issues:
        delivery(plan, plan.period, users, modules)
    return plan
