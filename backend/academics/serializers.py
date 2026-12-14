from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from rest_framework import serializers

from common.api import StateConflict, StrictCatalogSerializer
from curriculum.models import PROGRAM_STAGE_ERROR, CurriculumSemester

from .models import AcademicPeriod, AcademicYear, Section

YANGON = ZoneInfo("Asia/Yangon")


def within_year(start: datetime, end: datetime, first: date, last: date) -> bool:
    return start.astimezone(YANGON).date() >= first and (
        (end - timedelta(microseconds=1)).astimezone(YANGON).date() <= last
    )


class AcademicYearSerializer(StrictCatalogSerializer[AcademicYear]):
    name = serializers.CharField(max_length=150)

    class Meta:
        model = AcademicYear
        fields = ["id", "name", "starts_on", "ends_on"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        old = self.instance
        first: date = (
            attrs.get("starts_on", old.starts_on)
            if isinstance(old, AcademicYear)
            else attrs["starts_on"]
        )
        last: date = (
            attrs.get("ends_on", old.ends_on) if isinstance(old, AcademicYear) else attrs["ends_on"]
        )
        if first > last:
            raise serializers.ValidationError(
                {"ends_on": "End date must be on or after start date."}
            )
        if isinstance(old, AcademicYear) and any(
            not within_year(period.starts_at, period.ends_at, first, last)
            for period in old.periods.all()
        ):
            raise StateConflict("The dates would exclude an existing academic period.")
        return attrs


class AcademicPeriodSerializer(StrictCatalogSerializer[AcademicPeriod]):
    immutable = ("academic_year_id", "term")
    academic_year_id = serializers.PrimaryKeyRelatedField(
        source="academic_year", queryset=AcademicYear.objects.all()
    )
    term = serializers.ChoiceField(choices=[1, 2])

    class Meta:
        model = AcademicPeriod
        fields = ["id", "academic_year_id", "term", "starts_at", "ends_at"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        old = self.instance
        parent: AcademicYear = (
            old.academic_year if isinstance(old, AcademicPeriod) else attrs["academic_year"]
        )
        year = AcademicYear.objects.select_for_update().get(pk=parent.pk)
        start: datetime = (
            attrs.get("starts_at", old.starts_at)
            if isinstance(old, AcademicPeriod)
            else attrs["starts_at"]
        )
        end: datetime = (
            attrs.get("ends_at", old.ends_at)
            if isinstance(old, AcademicPeriod)
            else attrs["ends_at"]
        )
        if start >= end:
            raise serializers.ValidationError({"ends_at": "End time must be after start time."})
        if not within_year(start, end, year.starts_on, year.ends_on):
            raise serializers.ValidationError("Both dates must fall within the academic year.")
        overlaps = year.periods.filter(starts_at__lt=end, ends_at__gt=start)
        if isinstance(old, AcademicPeriod):
            overlaps = overlaps.exclude(pk=old.pk)
        if overlaps.exists():
            raise StateConflict("Academic periods in the same year cannot overlap.")
        return attrs


class SectionSerializer(StrictCatalogSerializer[Section]):
    immutable = ("academic_period_id", "curriculum_semester_id")
    academic_period_id = serializers.PrimaryKeyRelatedField(
        source="academic_period", queryset=AcademicPeriod.objects.all()
    )
    curriculum_semester_id = serializers.PrimaryKeyRelatedField(
        source="curriculum_semester", queryset=CurriculumSemester.objects.all()
    )

    class Meta:
        model = Section
        fields = ["id", "academic_period_id", "curriculum_semester_id", "name"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if self.instance is None:
            period, stage = attrs["academic_period"], attrs["curriculum_semester"]
            if not stage.curriculum.is_frozen:
                raise StateConflict("Freeze the curriculum version before creating a section.")
            if not stage.matches_program:
                raise serializers.ValidationError({"curriculum_semester_id": PROGRAM_STAGE_ERROR})
            if period.term != stage.term:
                raise serializers.ValidationError(
                    {"curriculum_semester_id": "Select a stage with the same term as the period."}
                )
        return attrs
