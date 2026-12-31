"""Explicit additive repair for placements imported independently of curriculum."""
from collections import defaultdict

from django.db import transaction
from django.db.models import F, Q

from academics.models import ModuleEnrollment, ModuleOffering, Term, TermCurriculumModule
from audit.models import AuditEvent
from core.errors import Conflict
from results.evidence import require_open


def protect_evidence(placement):
    if placement.module_enrollments.filter(
        Q(marks__isnull=False) | Q(submissions__isnull=False) | Q(assessment_extensions__isnull=False)
    ).exists():
        raise Conflict("protected_placement", "Placement has assessment evidence.")


@transaction.atomic
def reconcile_rosters(term_id, *, apply=False):
    term = Term.objects.select_for_update().get(pk=term_id)
    if term.state == "archived":
        raise Conflict("archived_term", "Archived rosters are read-only.")
    links = TermCurriculumModule.objects.filter(
        term_program_semester__term_program__term=term,
        term_program_semester__term_program__is_active=True,
        term_program_semester__is_active=True, is_active=True,
        curriculum_module__is_active=True, curriculum_module__module__is_active=True,
        curriculum_module__program_semester__is_active=True,
        curriculum_module__program_semester__program__is_active=True,
        curriculum_module__program_semester=F("term_program_semester__program_semester"),
        curriculum_module__program_semester__program=F("term_program_semester__term_program__program"),
        curriculum_module__module__semester_number=F("curriculum_module__program_semester__semester_number"),
    )
    mappings = defaultdict(list)
    for program, semester, mapping in links.values_list(
        "curriculum_module__program_semester__program_id",
        "curriculum_module__program_semester__semester_number", "curriculum_module_id"
    ):
        mappings[program, semester].append(mapping)
    desired = defaultdict(set)
    for placement in term.placements.filter(state="active", student__profile_state="active", student__user__is_active=True):
        for mapping in mappings[placement.program_id, placement.semester_number]:
            desired[mapping, placement.section_code].add(placement.pk)
    offers = {(o.curriculum_module_id, o.section_code): o for o in
              term.module_offerings.select_for_update().order_by("pk")}
    existing: defaultdict[int, dict[int, str]] = defaultdict(dict)
    for offer_id, placement_id, state in ModuleEnrollment.objects.filter(
        module_offering__term=term
    ).values_list("module_offering_id", "term_placement_id", "membership_state"):
        existing[offer_id][placement_id] = state
    counts = {"offerings": 0, "enrollments": 0, "protected": 0}
    for key, placements in sorted(desired.items()):
        offering = offers.get(key)
        if offering is None:
            counts["offerings"] += 1
            if apply:
                offering = ModuleOffering.objects.create(term=term, curriculum_module_id=key[0], section_code=key[1])
        prior = existing[offering.pk] if offering else {}
        missing = placements - prior.keys()
        counts["protected"] += sum(prior.get(pk, "active") != "active" for pk in placements)
        if offering and offering.state != "active":
            counts["protected"] += len(missing)
            continue
        counts["enrollments"] += len(missing)
        if missing and offering:
            require_open(offering.pk)
        if apply and missing:
            ModuleEnrollment.objects.bulk_create([
                ModuleEnrollment(module_offering=offering, term_placement_id=pk) for pk in sorted(missing)
            ])
    if apply and (counts["offerings"] or counts["enrollments"]):
        term.setup_revision += 1
        term.save(update_fields=["setup_revision"])
        AuditEvent.objects.create(action_code="rosters_reconciled", target_type="term",
                                  target_id=str(term.pk), metadata=counts)
    return counts
