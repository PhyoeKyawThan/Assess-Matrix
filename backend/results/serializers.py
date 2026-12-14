from typing import Any

from rest_framework import serializers

from .models import ResultSheet


class ResultSheetSummarySerializer(serializers.ModelSerializer[ResultSheet]):
    module_offering_id = serializers.UUIDField()
    offering_label = serializers.SerializerMethodField()

    class Meta:
        model = ResultSheet
        fields: tuple[str, ...] = (
            "id",
            "module_offering_id",
            "offering_label",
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
            {key: value for key, value in record.items() if key != "evidence"}
            for record in snapshot.records
        ]
