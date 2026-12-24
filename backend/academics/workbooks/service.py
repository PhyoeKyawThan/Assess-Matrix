"""Signed, actor-bound preview followed by an atomic, replay-safe confirmation."""

import hashlib
from typing import Any
from uuid import uuid4

from django.core import signing
from django.db import IntegrityError, transaction

from academics.models import AcademicImport, AcademicPeriod, AcademicYear
from accounts.models import User
from common.api import StateConflict
from curriculum.models import Module, Program
from enrollments.models import ProgramEnrollment, SemesterEnrollment
from teaching.models import ModuleEnrollment, ModuleOffering, TeachingAssignment

from .plan import Plan, build_plan
from .reader import read_workbook

SALT = "academics.workbooks.v1"
PREVIEW_SECONDS = 15 * 60
STALE = "The workbook or academic data changed. Preview the selected term again."


def file_identity(actor: User, content: bytes, term: int) -> dict[str, Any]:
    return {"actor": str(actor.pk), "file": hashlib.sha256(content).hexdigest(), "term": term}


def preview(actor: User, content: bytes, term: int) -> dict[str, Any]:
    plan = build_plan(read_workbook(content, term))
    token = None
    if not plan.book.issues:
        token = signing.dumps(
            {
                "source": file_identity(actor, content, term),
                "plan": plan.fingerprint(),
                "nonce": str(uuid4()),
            },
            salt=SALT,
        )
    return {**plan.report(), "preview_token": token}


def persist(plan: Plan) -> None:
    from results.services import invalidate_ready

    for offering in {
        link.module_offering
        for link in plan.additions.get(ModuleEnrollment, [])
        if not link.module_offering._state.adding
    }:
        invalidate_ready(offering)
    for model, rows in plan.removals.items():
        model.objects.filter(pk__in=[row.pk for row in rows]).delete()
    # UUIDs are preallocated. Insert each dependency before its children without
    # re-populating every class roster once per student.
    for model in (
        AcademicYear,
        AcademicPeriod,
        User,
        Module,
        Program,
        ProgramEnrollment,
        SemesterEnrollment,
        ModuleOffering,
        TeachingAssignment,
        ModuleEnrollment,
    ):
        if rows := plan.additions.get(model):
            model.objects.bulk_create(rows, batch_size=500)
    User.objects.bulk_update(plan.updates[User], ["first_name", "last_name"], batch_size=500)
    SemesterEnrollment.objects.bulk_update(
        plan.updates[SemesterEnrollment], ["roll_number", "section"], batch_size=500
    )
    ModuleEnrollment.objects.bulk_update(
        plan.updates[ModuleEnrollment], ["module_offering"], batch_size=500
    )
    TeachingAssignment.objects.bulk_update(
        plan.updates[TeachingAssignment], ["lecturer"], batch_size=500
    )


def confirm(actor: User, content: bytes, term: int, token: str) -> AcademicImport:
    try:
        payload = signing.loads(token, salt=SALT, max_age=PREVIEW_SECONDS)
    except signing.BadSignature as exc:
        raise StateConflict("Preview invalid or expired. Preview the workbook again.") from exc
    if payload["source"] != file_identity(actor, content, term):
        raise StateConflict(STALE)
    digest = hashlib.sha256(token.encode()).hexdigest()
    book = read_workbook(content, term)
    try:
        with transaction.atomic():
            prior = AcademicImport.objects.filter(preview_digest=digest, actor=actor).first()
            if prior:
                return prior
            plan = build_plan(book, lock=True)
            if book.issues or not plan.period or plan.fingerprint() != payload["plan"]:
                raise StateConflict(STALE)
            persist(plan)
            return AcademicImport.objects.create(
                actor=actor,
                academic_period=plan.period,
                academic_year_name=book.year,
                preview_digest=digest,
                summary=plan.report()["summary"],
            )
    except IntegrityError as exc:
        # A simultaneous retry may have committed after the receipt lookup.
        prior = AcademicImport.objects.filter(preview_digest=digest, actor=actor).first()
        if prior:
            return prior
        raise StateConflict(STALE) from exc
