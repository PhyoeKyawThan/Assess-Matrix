from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from academics.enrollment_api import PageQuery, paged
from academics.models import Term
from assessments.api import RevisionActionWrite, StrictSerializer
from assessments.common import STAFF_ROLES, audit, check_revision, datetime_text, request_digest, require_role
from core.errors import Conflict
from core.workflows import mutate, object_id, offering_for, page, validate
from notifications.events import enqueue
from results.evidence import ensure, evidence_for, manifest
from results.models import Publication, PublicationEntry, ResultSheet, ResultSnapshot


def sheet_data(sheet):
    return {"id": str(sheet.pk), "module_offering_id": str(sheet.module_offering_id), "version": sheet.version,
            "state": sheet.state, "revision": sheet.revision, "locked_at": datetime_text(sheet.locked_at)}


def publication_data(pub):
    return {"id": str(pub.pk), "term_id": str(pub.term_id), "scope_code": pub.scope_code,
            "state": pub.state, "revision": pub.revision, "published_at": datetime_text(pub.published_at)}


def snapshot_data(row):
    frozen = row.evidence
    publication = row.publication_entry.publication
    return {"id": str(row.pk), "result_sheet_id": str(row.result_sheet_id), "student_id": str(row.student_id),
            "module_enrollment_id": str(row.module_enrollment_id), "evidence_digest": row.evidence_digest,
            "created_at": datetime_text(row.created_at), "publication_id": str(publication.pk),
            "published_at": datetime_text(publication.published_at),
            "module_code": frozen["module"], "module_name": frozen["module_name"],
            "academic_year": frozen["academic_year"], "term_number": frozen["term"],
            "semester_number": frozen["semester"], "program_code": frozen["program"], "section_code": frozen["section"],
            "roll_number": frozen["roll"], "obtained": frozen["obtained"], "allocated": frozen["allocated"],
            "items": [{key: item[key] for key in ("code", "name", "category", "allocated", "obtained", "state")}
                      for item in frozen["items"]]}


@api_view(["GET", "POST"])
@transaction.atomic
def sheets(request, offering_id):
    require_role(request, {"lecturer"} | (STAFF_ROLES if request.method == "GET" else set()))
    offering = offering_for(request, object_id(offering_id), lock=request.method == "POST")
    rows = ResultSheet.objects.filter(module_offering=offering).order_by("pk")
    if request.method == "GET":
        return page(request, rows, sheet_data)

    def work():
        if rows.exists():
            raise Conflict("sheet_exists", "A result sheet already exists for this offering.")
        sheet = ResultSheet.objects.create(module_offering=offering)
        audit(request, "sheet_created", "result_sheet", sheet.pk)
        return sheet_data(sheet)

    return mutate(request, work, status=201)


TRANSITIONS = {
    "submit": ({"draft", "returned"}, "submitted"),
    "return": ({"submitted", "verified"}, "returned"),
    "verify": ({"submitted"}, "verified"),
    "lock": ({"verified"}, "locked"),
}


@api_view(["POST"])
@transaction.atomic
def transition(request, sheet_id, action):
    require_role(request, {"lecturer"} if action == "submit" else STAFF_ROLES)
    rows = ResultSheet.objects.filter(pk=object_id(sheet_id))
    offering = offering_for(request, rows.values_list("module_offering_id", flat=True).first(), lock=True)
    sheet = rows.select_for_update().get()

    def work():
        values = validate(RevisionActionWrite, request.data)
        check_revision(request, sheet)
        allowed, state = TRANSITIONS[action]
        ensure(sheet.state in allowed, "Invalid result review transition.")
        if action == "return":
            if not values.get("reason"):
                raise ValidationError({"reason": "A return reason is required."})
            sheet.review_digest = ""
        else:
            evidence = evidence_for(offering)
            digest = request_digest(evidence)
            if action == "submit":
                sheet.review_digest = digest
            else:
                ensure(sheet.review_digest == digest, "Evidence changed. Return the sheet for review.")
            if action == "lock":
                sheet.locked_at = timezone.now()
                ResultSnapshot.objects.bulk_create([
                    ResultSnapshot(result_sheet=sheet, module_enrollment_id=row["enrollment_id"],
                                   student_id=row["student_id"], evidence=row, evidence_digest=request_digest(row))
                    for row in evidence
                ])
        sheet.state = state
        sheet.revision += 1
        sheet.save()
        audit(request, "sheet_" + state, "result_sheet", sheet.pk, {"revision": sheet.revision, **values})
        return sheet_data(sheet)

    return mutate(request, work)


class Prepare(StrictSerializer):
    term_id = serializers.CharField()
    scope_code = serializers.ChoiceField(choices=["term", "module_offering", "program_semester"])
    scope_id = serializers.CharField(required=False)
    result_sheet_ids = serializers.ListField(child=serializers.CharField(), allow_empty=False)


def locked_term(pk):
    term = Term.objects.select_for_update().filter(pk=pk).first()
    if not term:
        raise NotFound()
    if term.state == "archived":
        raise Conflict("archived_term", "Archived terms are read-only.")
    return term


@api_view(["POST"])
@transaction.atomic
def prepare(request):
    require_role(request, STAFF_ROLES)
    values = validate(Prepare, request.data)
    term = locked_term(object_id(values["term_id"]))

    def work():
        scope = values["scope_code"]
        if scope != "term" and "scope_id" not in values:
            raise ValidationError({"scope_id": "Provide the offering or program semester ID."})
        scope_id = object_id(values.get("scope_id", str(term.pk)))
        ids = [object_id(pk) for pk in values["result_sheet_ids"]]
        snapshots, digest = manifest(term, scope, scope_id, ids)
        pub = Publication.objects.create(term=term, scope_code=scope, scope_id=scope_id, manifest_digest=digest)
        pub.sheets.set(ids)
        audit(request, "publication_prepared", "publication", pub.pk, {"count": len(snapshots)})
        return publication_data(pub)

    return mutate(request, work, status=201)


def find_publication(publication_id):
    pub = Publication.objects.filter(pk=object_id(publication_id)).first()
    if not pub:
        raise NotFound()
    return pub


@api_view(["GET"])
def publications(request):
    require_role(request, STAFF_ROLES)
    query = PageQuery(data=request.query_params)
    query.is_valid(raise_exception=True)
    search = query.validated_data.get("search", "").strip()
    rows = Publication.objects.all().order_by("-pk")
    if search:
        rows = rows.filter(Q(scope_code__icontains=search) | Q(state__icontains=search) |
                           Q(term__academic_year__label__icontains=search))
    return paged(request, rows, publication_data, query)


@api_view(["GET"])
def detail(request, publication_id):
    require_role(request, STAFF_ROLES)
    return Response({"data": publication_data(find_publication(publication_id))})


@api_view(["POST"])
@transaction.atomic
def publish(request, publication_id):
    require_role(request, STAFF_ROLES)
    target = find_publication(publication_id)
    term = locked_term(target.term_id)
    pub = Publication.objects.select_for_update().get(pk=target.pk)

    def work():
        validate(RevisionActionWrite, request.data)
        check_revision(request, pub)
        ensure(pub.state == "prepared", "Only prepared publications can be published.")
        rows, digest = manifest(term, pub.scope_code, pub.scope_id, list(pub.sheets.values_list("pk", flat=True)))
        ensure(pub.manifest_digest == digest, "Recreate the preview before publishing.")
        PublicationEntry.objects.bulk_create([PublicationEntry(publication=pub, snapshot=row) for row in rows])
        pub.state, pub.published_at, pub.published_by = "published", timezone.now(), request.user
        pub.revision += 1
        pub.save()
        recipients = ResultSnapshot.objects.filter(publication_entry__publication=pub).values_list("student__user_id", flat=True)
        enqueue("results_published", pub.pk, recipients)
        audit(request, "results_published", "publication", pub.pk, {"count": len(rows)})
        return publication_data(pub)

    return mutate(request, work)


@api_view(["GET"])
def my_results(request):
    require_role(request, {"student"})
    rows = ResultSnapshot.objects.filter(student__user=request.user, publication_entry__publication__state="published"
                                         ).select_related("publication_entry__publication").order_by("-created_at", "pk")
    return page(request, rows, snapshot_data)
