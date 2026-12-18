from typing import Any

from rest_framework import serializers

from .models import ResultSheet


class ResultSheetSummarySerializer(serializers.ModelSerializer[ResultSheet]):
    module_offering_id = serializers.UUIDField()
    offering_label = serializers.SerializerMethodField()
    program_code = serializers.CharField(source="module_offering.program_code", read_only=True)
    section = serializers.CharField(source="module_offering.section", read_only=True)

    class Meta:
        model = ResultSheet
        fields: tuple[str, ...] = (
            "id",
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
        snapshot = sheet.snapshots.order_by("-sheet_revision").first()
        if snapshot is None:
            return []
        return [
            {
                key: value
                for key, value in record.items()
                if key not in {"evidence", "program_code", "section"}
            }
            for record in snapshot.records
        ]
