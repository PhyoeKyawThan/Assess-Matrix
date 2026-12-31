"""Shared request and scope guards for transactional v2 workflows."""
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from academics.enrollment_api import PageQuery, paged
from academics.models import ModuleOffering, Term
from accounts.models import UserAccount
from assessments.common import lecturer_assigned_to_offering, record_idempotency, replay_idempotency
from core.errors import Conflict


def validate(schema, data):
    form = schema(data=data)
    form.is_valid(raise_exception=True)
    return form.validated_data


def object_id(value):
    if not isinstance(value, str) or not value.isascii() or not value.isdigit() or len(value) > 19 or not 0 < int(value) < 2**63:
        raise NotFound()
    return int(value)


def page(request, rows, serialize):
    query = PageQuery(data=request.query_params)
    query.is_valid(raise_exception=True)
    return paged(request, rows, serialize, query)


def receipt(pk, state):
    return {"id": str(pk), "state": state, "created_at": timezone.now().isoformat()}


def offering_for(request, pk, *, lock=False):
    """Serialize mutations on term then offering, including across co-teachers."""
    rows = ModuleOffering.objects.filter(pk=pk, state="active")
    if lock:
        term_id = rows.values_list("term_id", flat=True).first()
        if not term_id:
            raise NotFound()
        term = Term.objects.select_for_update().get(pk=term_id)
        if term.state == "archived":
            raise Conflict("archived_term", "Archived terms are read-only.")
        rows = rows.select_for_update()
    offering = rows.first()
    if not offering or (request.user.active_role == "lecturer" and not lecturer_assigned_to_offering(request.user, pk)):
        raise NotFound()
    return offering


@transaction.atomic
def mutate(request, work, *, status=200, payload=None):
    """Call only after role and object authorization. Lock even the first use of a key."""
    UserAccount.objects.select_for_update().get(pk=request.user.pk)
    params = {"method": request.method, "role": request.user.active_role,
              "body": request.data if payload is None else payload, "revision": request.headers.get("If-Match")}
    reserved = replay_idempotency(request, request.path, params)
    if isinstance(reserved, Response):
        return reserved
    result = work()
    body = {"data": result} if status != 204 else {}
    key, digest = reserved
    record_idempotency(request, request.path, key, digest, body, status)
    return Response(body if status != 204 else None, status=status)
