from typing import Any

from rest_framework import serializers

from .models import ResultSheet


class ResultSheetSummarySerializer(serializers.ModelSerializer[ResultSheet]):
    lecturers = serializers.SerializerMethodField()
    ready_by = serializers.SerializerMethodField()
    my_ready = serializers.SerializerMethodField()
    history = serializers.SerializerMethodField()

    def get_lecturers(self, sheet: ResultSheet) -> list[str]:
        return [
            a.lecturer.get_full_name() or a.lecturer.username
            for a in sheet.module_offering.teachers.all()
        ]

    def get_ready_by(self, sheet: ResultSheet) -> list[str]:
        return [
            a.actor.get_full_name() or a.actor.username
            for a in sheet.approvals.all()
            if a.cleared_at is None
        ]

    def get_my_ready(self, sheet: ResultSheet) -> bool:
        request = self.context.get("request")
        return bool(
            request
            and any(
                a.actor_id == request.user.pk and a.cleared_at is None
                for a in sheet.approvals.all()
            )
        )

    def get_history(self, sheet: ResultSheet) -> list[str]:
        rows = [
            f"{a.recorded_at.isoformat()} · {a.actor.username} · {a.status} · {a.reason}"
            for a in sheet.reviewevent_set.all()
        ]
        for a in sheet.approvals.all():
            rows.append(f"{a.recorded_at.isoformat()} · {a.actor.username} · READY · v{a.revision}")
            if a.cleared_at:
                rows.append(f"{a.cleared_at.isoformat()} · {a.actor.username} · CLEARED")
        return sorted(rows)

    module_offering_id = serializers.UUIDField()
    offering_label = serializers.SerializerMethodField()
    program_code = serializers.CharField(source="module_offering.program_code", read_only=True)
    section = serializers.CharField(source="module_offering.section", read_only=True)

    class Meta:
        model = ResultSheet
        fields: tuple[str, ...] = (
            "id",
            "lecturers",
            "ready_by",
            "my_ready",
            "history",
            "module_offering_id",
            "offering_label",
            "program_code",
            "section",
            "status",
            "revision",
            "return_reason",
        )

    def get_offering_label(self, sheet: ResultSheet) -> str:
        return str(sheet.module_offering)


class ResultSheetSerializer(ResultSheetSummarySerializer):
    records = serializers.SerializerMethodField()

    class Meta(ResultSheetSummarySerializer.Meta):
        fields = (*ResultSheetSummarySerializer.Meta.fields, "records")

    def get_records(self, sheet: ResultSheet) -> list[dict[str, Any]]:
        if sheet.status in ("DRAFT", "RETURNED"):
            from common.api import StateConflict

            from .services import build_evidence

            try:
                _, records = build_evidence(sheet.module_offering)
            except StateConflict:
                return []
            return [
                {k: v for k, v in r.items() if k not in ("program_code", "section")}
                for r in records
            ]
        snapshot = sheet.snapshots.order_by("-sheet_revision").first()
        if snapshot is None:
            return []
        return [
            {key: value for key, value in record.items() if key not in {"program_code", "section"}}
            for record in snapshot.records
        ]
