from typing import Any

from rest_framework import serializers

from common.api import StateConflict, StrictCatalogSerializer, StrictRequestSerializer

from .models import (
    MAX_STUDY_SEMESTERS,
    PROGRAM_STAGE_ERROR,
    Curriculum,
    CurriculumSemester,
    CurriculumSemesterModule,
    Module,
    ModuleProgram,
    Program,
    program_covers_year,
)

CODE = r"^[A-Z0-9][A-Z0-9_-]*$"


def editable_version(curriculum_id: Any) -> Curriculum:
    curriculum = Curriculum.objects.select_for_update().get(pk=curriculum_id)
    if curriculum.is_frozen:
        raise StateConflict("This curriculum version is frozen.")
    return curriculum


def fill_semesters(curriculum: Curriculum, duration: int) -> None:
    existing = set(curriculum.semesters.values_list("study_year", "term"))
    code = curriculum.program.code
    if any(year > duration and program_covers_year(code, year) for year, _ in existing):
        raise StateConflict("A draft curriculum already has semesters beyond that duration.")
    CurriculumSemester.objects.bulk_create(
        [
            CurriculumSemester(curriculum=curriculum, study_year=year, term=term)
            for year in range(1, duration + 1)
            for term in (1, 2)
            if program_covers_year(code, year) and (year, term) not in existing
        ]
    )


class ProgramSerializer(StrictCatalogSerializer[Program]):
    immutable = ("code",)
    code = serializers.RegexField(CODE, max_length=32)
    duration_years = serializers.ChoiceField(choices=[4, 5], required=False)

    class Meta:
        model = Program
        fields = ["id", "code", "name", "duration_years"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        code = self.instance.code if isinstance(self.instance, Program) else attrs["code"]
        if code == ModuleProgram.CST and "duration_years" in attrs:
            raise serializers.ValidationError(
                {"duration_years": "CST covers the common first year."}
            )
        return attrs

    def update(self, instance: Program, validated_data: dict[str, Any]) -> Program:
        duration = validated_data.get("duration_years")
        if duration is not None and duration != instance.duration_years:
            if instance.duration_years is not None:
                raise StateConflict("The program duration has already been set.")
            drafts = (
                Curriculum.objects.select_for_update()
                .filter(program=instance, is_frozen=False)
                .order_by("pk")
            )
            for curriculum in drafts:
                fill_semesters(curriculum, duration)
        return super().update(instance, validated_data)


class CurriculumSerializer(StrictCatalogSerializer[Curriculum]):
    immutable = ("program_id", "version")
    program_id = serializers.PrimaryKeyRelatedField(
        source="program", queryset=Program.objects.all()
    )
    is_frozen = serializers.BooleanField(required=False)

    class Meta:
        model = Curriculum
        fields = ["id", "program_id", "version", "is_frozen"]

    def create(self, validated_data: dict[str, Any]) -> Curriculum:
        program = Program.objects.select_for_update().get(pk=validated_data["program"].pk)
        curriculum = super().create(validated_data)
        if program.code == ModuleProgram.CST:
            fill_semesters(curriculum, 1)
        elif program.duration_years is not None:
            fill_semesters(curriculum, program.duration_years)
        return curriculum

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        version = self.instance
        if not isinstance(version, Curriculum):
            if "is_frozen" in attrs:
                raise serializers.ValidationError(
                    {"is_frozen": "Create an editable version first."}
                )
            return attrs
        if attrs.get("is_frozen") is not True:
            raise serializers.ValidationError({"is_frozen": "A frozen version cannot be reopened."})
        if version.is_frozen:
            return attrs
        stage_ids = [
            stage.pk for stage in version.semesters.select_related("curriculum__program")
            if stage.matches_program
        ]
        if not stage_ids or version.semesters.filter(
            pk__in=stage_ids, module_mappings__isnull=True
        ).exists():
            raise StateConflict("Add at least one module to every semester before freezing.")
        # Hold the module identities while the version becomes immutable.
        list(
            Module.objects.select_for_update()
            .filter(curriculum_mappings__curriculum_semester__curriculum=version)
            .order_by("pk")
            .values_list("pk", flat=True)
        )
        return attrs


class CurriculumSemesterSerializer(StrictCatalogSerializer[CurriculumSemester]):
    immutable = ("curriculum_id",)
    curriculum_id = serializers.PrimaryKeyRelatedField(
        source="curriculum", queryset=Curriculum.objects.all()
    )
    study_year = serializers.IntegerField(min_value=1, max_value=32767)
    term = serializers.ChoiceField(choices=[1, 2])
    program_code = serializers.CharField(source="curriculum.program.code", read_only=True)
    curriculum_version = serializers.CharField(source="curriculum.version", read_only=True)

    class Meta:
        model = CurriculumSemester
        fields = ["id", "curriculum_id", "program_code", "curriculum_version", "study_year", "term"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        old = self.instance
        curriculum = editable_version(attrs["curriculum"].pk if old is None else old.curriculum_id)
        if (
            curriculum.program.code == ModuleProgram.CST
            or curriculum.program.duration_years is not None
        ):
            raise StateConflict("This program's semesters are managed by its duration.")
        year = attrs.get("study_year", getattr(old, "study_year", 1))
        if not program_covers_year(curriculum.program.code, year):
            raise serializers.ValidationError({"study_year": PROGRAM_STAGE_ERROR})
        return attrs


class ModuleSerializer(StrictCatalogSerializer[Module]):
    immutable = ("code",)
    code = serializers.RegexField(CODE, max_length=32)

    class Meta:
        model = Module
        fields = ["id", "code", "title"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        module = self.instance
        if (
            isinstance(module, Module)
            and attrs.get("title", module.title) != module.title
            and (
                module.curriculum_mappings.filter(
                    curriculum_semester__curriculum__is_frozen=True
                ).exists()
            )
        ):
            raise StateConflict("The title is part of a frozen curriculum version.")
        return attrs


class NewModuleSerializer(StrictRequestSerializer):
    code = serializers.RegexField(CODE, max_length=32)
    title = serializers.CharField(max_length=150)


class SemesterModuleSerializer(ModuleSerializer):
    code = serializers.RegexField(CODE, max_length=32)
    semester = serializers.IntegerField(min_value=1, max_value=MAX_STUDY_SEMESTERS)
    program_name = serializers.ChoiceField(choices=ModuleProgram.choices)

    class Meta:
        model = Module
        fields = ["id", "code", "title", "semester", "program_name"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        module = self.instance
        semester = attrs.get("semester", getattr(module, "semester", None))
        program = attrs.get("program_name", getattr(module, "program_name", None))
        if isinstance(module, Module):
            classification_changed = (semester, program) != (module.semester, module.program_name)
            if not classification_changed:
                return super().validate(attrs)
            if (
                module.curriculum_mappings.exists()
                or module.moduleoffering_set.exists()
                or module.academicyearlecturer_set.exists()
            ):
                raise StateConflict(
                    "This module's semester and program are in use by curriculum or teaching."
                )
        if semester is None:
            raise serializers.ValidationError({"semester": "Select a semester."})
        first_year = semester <= 2
        allowed = (ModuleProgram.CST,) if first_year else (ModuleProgram.CS, ModuleProgram.CT)
        if program not in allowed:
            message = (
                "Semesters 1 and 2 require CST."
                if first_year
                else "Semesters 3 to 10 require CS or CT."
            )
            raise serializers.ValidationError({"program_name": message})
        return super().validate(attrs)


class CurriculumSemesterModuleSerializer(StrictCatalogSerializer[CurriculumSemesterModule]):
    immutable = ("curriculum_semester_id", "new_module")
    curriculum_semester_id = serializers.PrimaryKeyRelatedField(
        source="curriculum_semester", queryset=CurriculumSemester.objects.all()
    )
    module_id = serializers.PrimaryKeyRelatedField(
        source="module", queryset=Module.objects.all(), required=False
    )
    new_module = NewModuleSerializer(required=False, write_only=True)

    class Meta:
        model = CurriculumSemesterModule
        fields = ["id", "curriculum_semester_id", "module_id", "new_module"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        old = self.instance
        if old is None and ("module" in attrs) == ("new_module" in attrs):
            raise serializers.ValidationError("Select an existing module or enter a new one.")
        stage = attrs["curriculum_semester"] if old is None else old.curriculum_semester
        editable_version(stage.curriculum_id)
        if not stage.matches_program:
            raise serializers.ValidationError({"curriculum_semester_id": PROGRAM_STAGE_ERROR})
        module = attrs.get("module")
        if module is not None:
            module = Module.objects.select_for_update().get(pk=module.pk)
            if module.semester is not None and module.semester != stage.number:
                raise StateConflict("The module is assigned to a different semester.")
        return attrs

    def create(self, validated_data: dict[str, Any]) -> CurriculumSemesterModule:
        new_module = validated_data.pop("new_module", None)
        if new_module is not None:
            validated_data["module"] = Module.objects.create(**new_module)
        return super().create(validated_data)


class EditorSemesterSerializer(CurriculumSemesterSerializer):
    modules = serializers.SerializerMethodField()

    class Meta(CurriculumSemesterSerializer.Meta):
        fields = [*CurriculumSemesterSerializer.Meta.fields, "modules"]

    def get_modules(self, semester: CurriculumSemester) -> Any:
        return ModuleSerializer(
            [mapping.module for mapping in semester.module_mappings.all()], many=True
        ).data


class CurriculumEditorSerializer(CurriculumSerializer):
    semesters = serializers.SerializerMethodField()

    class Meta(CurriculumSerializer.Meta):
        fields = [*CurriculumSerializer.Meta.fields, "semesters"]

    def get_semesters(self, curriculum: Curriculum) -> Any:
        stages = [stage for stage in curriculum.semesters.all() if stage.matches_program]
        return EditorSemesterSerializer(stages, many=True).data
