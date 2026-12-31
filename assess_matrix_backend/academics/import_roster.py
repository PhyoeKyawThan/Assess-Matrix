"""Batch writes for the confirmed term workbook. The caller holds the term lock."""
from collections import defaultdict

from django.db import IntegrityError, transaction
from django.utils import timezone

from academics.models import ModuleEnrollment, ModuleOffering, TermCurriculumModule, TermPlacement
from academics.rosters import protect_evidence
from accounts.models import LecturerProfile, RoleAssignment, StudentProfile, UserAccount
from core.errors import Conflict
from results.evidence import require_open


def provision(identities, names):
    current = UserAccount.objects.select_for_update().filter(email__in=identities).order_by("pk")
    accounts = {u.email: u for u in current}
    pending = []
    for email in sorted(identities.keys() - accounts.keys()):
        if not names.get(email) or UserAccount.objects.normalize_login_id(email) != email:
            raise Conflict("stale_revision", "An account changed. Preview the workbook again.")
        user = UserAccount(email=email, login_id=email, display_name=names[email], password_change_required=True)
        user.set_password(email)
        pending.append(user)
    if pending:
        UserAccount.objects.bulk_create(pending, batch_size=250)
        accounts = {u.email: u for u in current.all()}
    if len(accounts) != len(identities) or any(not u.is_active for u in accounts.values()):
        raise Conflict("stale_revision", "An identity is inactive or ambiguous.")
    required = {(accounts[email].pk, role) for email, roles in identities.items() for role in roles}
    existing = RoleAssignment.objects.select_for_update().filter(user_id__in=[u.pk for u in accounts.values()])
    for assignment in existing:
        pair = (assignment.user_id, assignment.role)
        if pair in required and not assignment.active:
            raise Conflict("stale_revision", "An assigned role is inactive.")
        required.discard(pair)
    RoleAssignment.objects.bulk_create([RoleAssignment(user_id=uid, role=role) for uid, role in sorted(required)])
    for role, model in (("student", StudentProfile), ("lecturer", LecturerProfile)):
        ids = {accounts[email].pk for email, roles in identities.items() if role in roles}
        for profile in model.objects.select_for_update().filter(user_id__in=ids):
            if profile.profile_state != "active":
                raise Conflict("stale_revision", "A profile is inactive.")
            ids.remove(profile.user_id)
        model.objects.bulk_create([model(user_id=uid) for uid in sorted(ids)])
    return accounts


def place(term, rows, programs):
    students = {s.user.email: s.pk for s in StudentProfile.objects.filter(
        user__email__in=[r["email"] for r in rows]).select_related("user")}
    current = TermPlacement.objects.select_for_update().filter(term=term, student_id__in=students.values())
    existing = {p.student_id: p for p in current}
    new = []
    for row in rows:
        student_id = students[row["email"]]
        values = {"program_id": programs[row["program_code"]].program_id,
                  "semester_number": row["semester_number"], "roll_number": row["roll_number"],
                  "section_code": row["section_code"]}
        placement = existing.get(student_id)
        if not placement:
            new.append(TermPlacement(student_id=student_id, term=term, **values))
            continue
        if placement.state != "active":
            raise Conflict("protected_placement", "An inactive placement needs a reviewed correction.")
        if any(getattr(placement, k) != v for k, v in values.items()):
            protect_evidence(placement)
            for key, value in values.items():
                setattr(placement, key, value)
            placement.revision += 1
            placement.save(update_fields=[*values, "revision"])
            placement.module_enrollments.filter(membership_state="active").exclude(
                module_offering__curriculum_module__program_semester__program_id=placement.program_id,
                module_offering__curriculum_module__program_semester__semester_number=placement.semester_number,
                module_offering__section_code=placement.section_code,
            ).update(
                membership_state="ended", ended_at=timezone.now())
    TermPlacement.objects.bulk_create(new)
    links = TermCurriculumModule.objects.filter(
        term_program_semester__term_program__term=term, term_program_semester__term_program__is_active=True,
        term_program_semester__is_active=True, is_active=True, curriculum_module__is_active=True,
        curriculum_module__module__is_active=True)
    cohorts = defaultdict(list)
    for pid, number, mapping in links.values_list("curriculum_module__program_semester__program_id",
                                                "curriculum_module__program_semester__semester_number",
                                                "curriculum_module_id"):
        cohorts[pid, number].append(mapping)
    groups = defaultdict(list)
    for placement in current.all():
        for mapping in cohorts[placement.program_id, placement.semester_number]:
            groups[mapping, placement.section_code].append(placement.pk)
    for (mapping, section), placements in sorted(groups.items()):
        offering, _ = ModuleOffering.objects.get_or_create(term=term, curriculum_module_id=mapping, section_code=section)
        if offering.state != "active":
            raise Conflict("inactive_offering", "The section offering is inactive.")
        existing_ids = set(offering.enrollments.filter(term_placement_id__in=placements,
                           membership_state="active").values_list("term_placement_id", flat=True))
        missing = set(placements) - existing_ids
        if missing:
            require_open(offering.pk)
            ended = offering.enrollments.filter(term_placement_id__in=missing)
            if ended.exists():
                raise Conflict("ended_enrollment", "An ended membership requires a reviewed correction.")
            ModuleEnrollment.objects.bulk_create([
                ModuleEnrollment(module_offering=offering, term_placement_id=pk) for pk in sorted(missing)
            ])


def apply_roster(term, placements, programs, identities, names):
    try:
        with transaction.atomic():
            accounts = provision(identities, names)
            place(term, placements, programs)
            return accounts
    except IntegrityError as exc:
        raise Conflict("stale_revision", "Roster or account changed. Preview the workbook again.") from exc
