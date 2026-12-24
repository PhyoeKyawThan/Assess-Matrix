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
    removals: dict[type[Model], list[Any]] = field(default_factory=lambda: defaultdict(list))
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

    def remove(self, resource: str, obj: Model) -> None:
        if obj not in self.removals[type(obj)]:
            self.removals[type(obj)].append(obj)
            counts = self.counts.setdefault(resource, {"created": 0, "updated": 0, "skipped": 0})
            counts["deleted"] = counts.get("deleted", 0) + 1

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
        (
            "Students",
            "student_id",
            User.Role.STUDENT,
            book.enrollments,
        ),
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
    references = list(book.assignments)
    codes = {r["module_code"] for r in [*book.rows["Modules"], *references]}
    semesters = {r.semester for r in book.enrollments}
    query = Module.objects.filter(Q(code__in=codes) | Q(semester__in=semesters)).order_by("pk")
    modules = {module.code: module for module in plan.query(query)}
    for row in book.rows["Modules"]:
        code = row["module_code"]
        if code not in modules:
            modules[code] = plan.add(
                "modules", Module(code=code, title=row["title"], semester=row.semester, program_codes=row["program_codes"].split(","))
            )
        elif (modules[code].title, modules[code].semester, sorted(modules[code].program_codes)) != (
            row["title"], row.semester, row["program_codes"].split(",")
        ):
            book.error(
                row, "module_code", "This code has different details in Modules. Correct the module catalog first."
            )
        else:
            plan.skip("modules", modules[code])
    for row in references:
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
    """Plan auto-generated module offerings, complete rosters and lecturer teams."""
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
    modules.update({offering.module.code: offering.module for offering in offerings.values()})
    saved = [o.pk for o in offerings.values()]
    result_states = {
        row.module_offering_id: row.status
        for row in plan.query(ResultSheet.objects.filter(module_offering_id__in=saved))
    }
    protected = set(result_states) | set(
        plan.query(AssessmentPlan.objects.filter(module_offering_id__in=saved)).values_list(
            "module_offering_id", flat=True
        )
    )
    staff: dict[UUID, dict[UUID, TeachingAssignment]] = defaultdict(dict)
    for assignment in plan.query(
        TeachingAssignment.objects.filter(module_offering_id__in=saved)
    ):
        staff[assignment.module_offering_id][assignment.lecturer_id] = assignment
    frozen = {
        (o.module.semester, o.program_code, o.section)
        for o in offerings.values()
        if result_states.get(o.pk) in FROZEN_STATES
    }

    cohorts: dict[Cohort, list[SemesterEnrollment]] = defaultdict(list)
    placements_in_scope = placements(plan, period, users, frozen)
    plan.existing.update(
        f"placement:{row.pk}:{row.semester}:{row.program_code}:{row.section}:{row.roll_number}"
        for row in plan.query(SemesterEnrollment.objects.filter(academic_period=period))
    )
    for placement in placements_in_scope:
        cohorts[placement.semester, placement.program_code, placement.section].append(placement)

    assignment_rows: dict[Delivery, list[Row]] = defaultdict(list)
    assignment_codes: set[tuple[str, str, str, str]] = set()
    groups: dict[tuple[int, str], set[str]] = defaultdict(set)
    for (semester, program, section) in cohorts:
        groups[semester, program].add(section)
    for offering in offerings.values():
        if offering.program_code != LEGACY and (
            staff[offering.pk] or offering.pk in protected
        ):
            groups[offering.module.semester, offering.program_code].add(offering.section)
    for row in book.assignments:
        module = modules[row["module_code"]]
        program, section = row["program_code"], row["section"]
        valid = {"CST"} if module.semester <= 2 else {"CS", "CT"}
        if program not in valid or program not in module.program_codes:
            book.error(row, "program_code", "This module is not mapped to the selected program.")
            continue
        groups[module.semester, program].add(section)
        assignment_rows[module.pk, program, section].append(row)
        assignment_codes.add((module.code, program, section, row["lecturer_id"]))

    # Enforce one section mode for each semester/program across placements and assignments.
    mixed = {
        (semester, program)
        for (semester, program), sections in groups.items()
        if "" in sections and any(sections)
    }
    for row in book.enrollments:
        if (row.semester, row["program_code"]) in mixed:
            book.error(row, "section", MIXED)
    by_id = {module.pk: module for module in modules.values()}
    for key, rows in assignment_rows.items():
        if (by_id[key[0]].semester, key[1]) in mixed:
            book.error(rows[0], "section", MIXED)
    if mixed and not book.issues:
        book.error(anchor, "section", MIXED)

    targets: set[Delivery] = set()
    size = 0
    for (semester, program, section), members in cohorts.items():
        matching = [
            module for module in modules.values()
            if module.semester == semester and program in module.program_codes
        ]
        if not matching:
            for placement in members:
                book.error(
                    next((r for r in book.enrollments if r["student_id"] == placement.student.username), anchor),
                    "semester",
                    f"No modules are mapped to semester {semester} and {program}.",
                )
        targets.update((module.pk, program, section) for module in matching)
        size += len(members) * len(matching)
    if size > MAX_ROSTER_ROWS:
        book.error(
            anchor,
            "academic_year",
            "Process fewer semesters together. This import exceeds 50,000 roster links.",
        )
        return
    targets.update(assignment_rows)
    # Keep staffed and protected existing offerings, including sections with no current students.
    for key, offering in offerings.items():
        if offering.program_code == LEGACY:
            if offering.pk in protected:
                book.error(anchor, "academic_year", RECONCILE)
            continue
        if offering.program_code in offering.module.program_codes and (
            staff[offering.pk] or offering.pk in protected
        ):
            targets.add(key)
        elif offering.program_code not in offering.module.program_codes and offering.pk in protected:
            book.error(anchor, "academic_year", PROTECTED)

    # Each cohort is automatically attached to every mapped module. Assignment rows may
    # additionally create an offering for a class that has not been enrolled yet.
    created_offerings: dict[Delivery, ModuleOffering] = dict(offerings)
    for key in sorted(targets, key=lambda k: (by_id[k[0]].code, k[1], k[2])):
        mid, program, section = key
        module = by_id[mid]
        if program not in module.program_codes:
            row = assignment_rows.get(key, [anchor])[0]
            book.error(row, "program_code", "This module is not mapped to the selected program.")
            continue
        if (mid, LEGACY, "") in offerings:
            book.error(assignment_rows.get(key, [anchor])[0], "module_code", RECONCILE)
            continue
        offering = created_offerings.get(key)
        if offering is None:
            offering = plan.add(
                "offerings",
                ModuleOffering(
                    academic_period=period,
                    module=module,
                    program_code=program,
                    section=section,
                    enrollment_mode="REQUIRED",
                    elective_group="",
                ),
            )
            created_offerings[key] = offering
        elif not offering._state.adding:
            plan.skip("offerings", offering)
        existing_team = staff[offering.pk]
        requested = assignment_rows.get(key, [])
        requested_ids = {users[row["lecturer_id"]].pk for row in requested}
        if requested and existing_team.keys() != requested_ids:
            if offering.pk in protected:
                book.error(requested[0], "lecturer_id", PROTECTED)
                continue
            if len(existing_team) == len(requested_ids) == 1:
                previous = next(iter(existing_team.values()))
                new_lecturer_id = next(iter(requested_ids))
                new_lecturer = users[next(row["lecturer_id"] for row in requested)]
                plan.change(
                    "assignments", previous, requested[0],
                    f"{module.code} · {program} {section}".strip(),
                    "lecturer_id", previous.lecturer.username, new_lecturer.username,
                )
                previous.lecturer = new_lecturer
                existing_team = {new_lecturer_id: previous}
            else:
                for lecturer_id, previous in existing_team.items():
                    if lecturer_id not in requested_ids:
                        plan.remove("assignments", previous)
                existing_team = {k: v for k, v in existing_team.items() if k in requested_ids}
        for row in requested:
            lecturer = users[row["lecturer_id"]]
            prior = existing_team.get(lecturer.pk)
            if prior:
                plan.skip("assignments", prior)
            elif offering.pk in protected:
                book.error(row, "lecturer_id", PROTECTED)
            else:
                plan.add(
                    "assignments", TeachingAssignment(module_offering=offering, lecturer=lecturer)
                )

    if any(key not in created_offerings for key in targets):
        return
    old_entries = list(
        plan.query(
            ModuleEnrollment.objects.filter(
                Q(module_offering_id__in=[o.pk for o in offerings.values()])
                | Q(semester_enrollment_id__in=plan.moves)
            ).select_related("module_offering", "semester_enrollment")
        )
    )
    roster: dict[tuple[UUID, UUID], ModuleEnrollment] = {}
    for entry in old_entries:
        pair = (entry.module_offering.module_id, entry.semester_enrollment_id)
        if pair in roster:
            book.error(anchor, "section", "More than one module roster link exists for a student.")
            return
        roster[pair] = entry

    targets_for_cohort = [created_offerings[key] for key in targets]
    protected_students = set(
        plan.query(
            PerformanceTarget.objects.filter(
                module_offering_id__in=[o.pk for o in offerings.values()],
                student_id__in=[p.student_id for p in placements_in_scope if p.pk in plan.moves],
            )
        ).values_list("student_id", flat=True)
    )
    for key in sorted(targets, key=lambda k: (by_id[k[0]].code, k[1], k[2])):
        offering = created_offerings[key]
        members = cohorts.get((offering.module.semester, offering.program_code, offering.section), [])
        if offering.pk in protected and result_states.get(offering.pk) in FROZEN_STATES:
            expected = {(offering.module_id, placement.pk) for placement in members}
            missing = expected - roster.keys()
            if missing:
                book.error(anchor, "academic_year", f"The {offering.module.code} roster is frozen.")
                continue
        for placement in members:
            prior = roster.get((offering.module_id, placement.pk))
            if prior and prior.module_offering_id == offering.pk:
                plan.skip("rosters", prior)
                continue
            if offering.pk in protected:
                book.error(anchor, "academic_year", f"The {offering.module.code} roster is protected.")
                continue
            if prior:
                old = prior.module_offering
                if (
                    placement.pk not in plan.moves
                    or old.program_code == LEGACY
                    or old.pk in protected
                    or placement.student_id in protected_students
                ):
                    book.error(
                        plan.moves.get(placement.pk, anchor),
                        "section",
                        "Assessment work, results or a performance target protect this placement.",
                    )
                    continue
                prior.module_offering = offering
                plan.updates[ModuleEnrollment].append(prior)
                plan.count("rosters", "updated")
            else:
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
