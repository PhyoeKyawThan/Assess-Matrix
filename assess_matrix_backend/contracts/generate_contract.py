"""Generate the clean-room OpenAPI, TypeScript declarations and Postman collection."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent


def obj(properties: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    value: dict[str, Any] = {"type": "object", "properties": properties, "additionalProperties": False}
    if required:
        value["required"] = required
    return value


def ref(name: str) -> dict[str, str]:
    return {"$ref": f"#/components/schemas/{name}"}


S: dict[str, Any] = {
    "Id": {"type": "string", "minLength": 1, "description": "Opaque decimal database identifier; clients must not parse it as a JavaScript number."},
    "DecimalString": {"type": "string", "pattern": "^(0|[1-9][0-9]*)(\\.[0-9]+)?$", "description": "Exact non-negative decimal text. Precision and scale remain subject to U04; the server never rounds input."},
    "AssessmentMark": {"type": "string", "maxLength": 6, "pattern": "^(?:0|[1-9][0-9]?)(?:\\.[0-9]{1,2})?$|^100(?:\\.0{1,2})?$", "description": "Exact assessment mark or allocation from 0.00 through 100.00, with at most two fractional digits. The server rejects excess precision without rounding."},
    "Date": {"type": "string", "format": "date"},
    "DateTime": {"type": "string", "format": "date-time", "description": "ISO 8601 timestamp with an explicit UTC offset."},
    "RoleCode": {"type": "string", "enum": ["administrator", "student_affairs", "lecturer", "student"]},
    "ErrorField": obj({"field": {"type": "string"}, "message": {"type": "string"}, "code": {"type": "string"}}, ["field", "message", "code"]),
    "ErrorEnvelope": obj({"error": obj({"code": {"type": "string"}, "detail": {"type": "string"}, "fields": {"type": "array", "items": ref("ErrorField")}, "request_id": {"type": "string"}}, ["code", "detail", "fields", "request_id"])}, ["error"]),
    "Page": obj({"number": {"type": "integer", "minimum": 1}, "size": {"type": "integer", "minimum": 1, "maximum": 100}, "total": {"type": "integer", "minimum": 0}, "next": {"type": ["string", "null"], "format": "uri"}, "previous": {"type": ["string", "null"], "format": "uri"}}, ["number", "size", "total", "next", "previous"]),
}

S.update({
    "Account": obj({"id": ref("Id"), "login_id": {"type": "string", "format": "email"}, "display_name": {"type": "string"}, "email": {"type": "string", "format": "email"}, "is_active": {"type": "boolean"}, "active_roles": {"type": "array", "items": ref("RoleCode")}, "revision": {"type": "integer", "minimum": 1, "description": "Current account revision used by If-Match on account and preference updates."}}, ["id", "login_id", "display_name", "email", "is_active", "active_roles", "revision"]),
    "Student": obj({"id": ref("Id"), "account": ref("Account"), "profile_state": {"type": "string"}}, ["id", "account", "profile_state"]),
    "Lecturer": obj({"id": ref("Id"), "account": ref("Account"), "profile_state": {"type": "string"}}, ["id", "account", "profile_state"]),
    "AcademicYear": obj({"id": ref("Id"), "label": {"type": "string"}, "start_date": ref("Date"), "end_date": ref("Date"), "state": {"type": "string"}, "revision": {"type": "integer", "minimum": 1}}, ["id", "label", "start_date", "end_date", "state", "revision"]),
    "Term": obj({"id": ref("Id"), "academic_year_id": ref("Id"), "term_number": {"type": "integer", "enum": [1, 2]}, "start_date": ref("Date"), "end_date": ref("Date"), "setup_revision": {"type": "integer", "minimum": 1, "description": "Current term revision used by If-Match."}, "state": {"type": "string"}}, ["id", "academic_year_id", "term_number", "start_date", "end_date", "setup_revision", "state"]),
    "Program": obj({"id": ref("Id"), "code": {"type": "string"}, "name": {"type": "string"}, "is_active": {"type": "boolean"}, "revision": {"type": "integer", "minimum": 1}}, ["id", "code", "name", "is_active", "revision"]),
    "ProgramSemester": obj({"id": ref("Id"), "program_id": ref("Id"), "semester_number": {"type": "integer", "minimum": 1}, "is_active": {"type": "boolean"}, "revision": {"type": "integer", "minimum": 1}}, ["id", "program_id", "semester_number", "is_active", "revision"]),
    "TermProgram": obj({"id": ref("Id"), "term_id": ref("Id"), "program_id": ref("Id"), "is_active": {"type": "boolean"}, "revision": {"type": "integer", "minimum": 1}}, ["id", "term_id", "program_id", "is_active", "revision"]),
    "TermProgramSemester": obj({"id": ref("Id"), "term_program_id": ref("Id"), "program_semester_id": ref("Id"), "program_id": ref("Id"), "semester_number": {"type": "integer", "minimum": 1}, "is_active": {"type": "boolean"}, "revision": {"type": "integer", "minimum": 1}}, ["id", "term_program_id", "program_semester_id", "program_id", "semester_number", "is_active", "revision"]),
    "TermCurriculumModule": obj({"id": ref("Id"), "term_program_semester_id": ref("Id"), "curriculum_module_id": ref("Id"), "module_id": ref("Id"), "module_code": {"type": "string"}, "module_name": {"type": "string"}, "is_active": {"type": "boolean"}, "revision": {"type": "integer", "minimum": 1}}, ["id", "term_program_semester_id", "curriculum_module_id", "module_id", "module_code", "module_name", "is_active", "revision"]),
    "ProgramSemesterBulkResult": obj({"created": {"type": "array", "items": ref("ProgramSemester")}, "skipped_existing": {"type": "array", "items": {"type": "integer", "minimum": 1}}}, ["created", "skipped_existing"]),
    "TermCurriculumModuleBulkResult": obj({"created": {"type": "array", "items": ref("TermCurriculumModule")}, "skipped_existing": {"type": "array", "items": ref("Id")}}, ["created", "skipped_existing"]),
    "Module": obj({"id": ref("Id"), "code": {"type": "string"}, "name": {"type": "string"}, "semester_number": {"type": "integer", "minimum": 1}, "is_active": {"type": "boolean"}, "revision": {"type": "integer", "minimum": 1}}, ["id", "code", "name", "semester_number", "is_active", "revision"]),
    "CurriculumModule": obj({"id": ref("Id"), "module_id": ref("Id"), "program_semester_id": ref("Id"), "is_active": {"type": "boolean"}, "revision": {"type": "integer", "minimum": 1}}, ["id", "module_id", "program_semester_id", "is_active", "revision"]),
    "TermPlacement": obj({"id": ref("Id"), "student_id": ref("Id"), "term_id": ref("Id"), "program_id": ref("Id"), "semester_number": {"type": "integer", "minimum": 1}, "roll_number": {"type": "string"}, "section_code": {"type": "string"}, "state": {"type": "string"}, "revision": {"type": "integer", "minimum": 1}}, ["id", "student_id", "term_id", "program_id", "semester_number", "roll_number", "section_code", "state", "revision"]),
    "ModuleOffering": obj({"id": ref("Id"), "term_id": ref("Id"), "curriculum_module_id": ref("Id"), "module_code": {"type": "string"}, "module_name": {"type": "string"}, "program_id": ref("Id"), "semester_number": {"type": "integer"}, "section_code": {"type": "string"}, "state": {"type": "string"}}, ["id", "term_id", "curriculum_module_id", "module_code", "module_name", "program_id", "semester_number", "section_code", "state"]),
    "ModuleEnrollment": obj({"id": ref("Id"), "module_offering_id": ref("Id"), "term_placement_id": ref("Id"), "membership_state": {"type": "string"}}, ["id", "module_offering_id", "term_placement_id", "membership_state"]),
    "TeachingAssignment": obj({"id": ref("Id"), "module_offering_id": ref("Id"), "lecturer_id": ref("Id"), "responsibility_code": {"type": "string"}, "assigned_at": ref("DateTime"), "ended_at": {"anyOf": [ref("DateTime"), {"type": "null"}]}}, ["id", "module_offering_id", "lecturer_id", "responsibility_code", "assigned_at", "ended_at"]),
    "AssessmentExtension": obj({"id": ref("Id"), "student_id": ref("Id"), "assessment_item_id": ref("Id"), "revised_deadline": ref("DateTime"), "reason": {"type": "string"}, "revision": {"type": "integer", "minimum": 1}}, ["id", "student_id", "assessment_item_id", "revised_deadline", "reason", "revision"]),
    "BulkMarkResult": obj({"written_count": {"type": "integer", "minimum": 0}, "revision": {"type": "integer", "minimum": 1}, "marks": {"type": "array", "items": ref("StudentAssessment")}}, ["written_count", "revision", "marks"]),
    "CsrfToken": obj({"csrf_token": {"type": "string"}}, ["csrf_token"]),
    "AssessmentCategory": obj({"id": ref("Id"), "code": {"type": "string"}, "name": {"type": "string"}, "is_active": {"type": "boolean"}, "revision": {"type": "integer", "minimum": 1}}, ["id", "code", "name", "is_active", "revision"]),
    "PlanCategory": obj({"id": ref("Id"), "assessment_category_id": ref("Id"), "category_code": {"type": "string"}, "allocated_marks": ref("AssessmentMark"), "position": {"type": "integer", "minimum": 1}}, ["id", "assessment_category_id", "category_code", "allocated_marks", "position"]),
    "AssessmentPlan": obj({"id": ref("Id"), "term_id": ref("Id"), "curriculum_module_id": ref("Id"), "total_mark": ref("AssessmentMark"), "scheduled_start_at": {"anyOf": [ref("DateTime"), {"type": "null"}]}, "scheduled_end_at": {"anyOf": [ref("DateTime"), {"type": "null"}]}, "state": {"type": "string", "enum": ["draft", "active", "retired"]}, "revision": {"type": "integer", "minimum": 1}, "categories": {"type": "array", "items": ref("PlanCategory")}}, ["id", "term_id", "curriculum_module_id", "total_mark", "scheduled_start_at", "scheduled_end_at", "state", "revision", "categories"]),
    "AssessmentItem": obj({"id": ref("Id"), "assessment_plan_id": ref("Id"), "plan_category_id": ref("Id"), "module_offering_id": ref("Id"), "item_code": {"type": "string"}, "item_name": {"type": "string"}, "distributed_mark": ref("AssessmentMark"), "mode_code": {"type": "string", "enum": ["online", "in_person", "hybrid"]}, "opens_at": {"anyOf": [ref("DateTime"), {"type": "null"}]}, "closes_at": {"anyOf": [ref("DateTime"), {"type": "null"}]}, "state": {"type": "string", "enum": ["draft", "published", "closed", "cancelled"]}, "revision": {"type": "integer", "minimum": 1}}, ["id", "assessment_plan_id", "plan_category_id", "module_offering_id", "item_code", "item_name", "distributed_mark", "mode_code", "opens_at", "closes_at", "state", "revision"]),
    "StudentAssessment": obj({"id": ref("Id"), "student_id": ref("Id"), "assessment_item_id": ref("Id"), "total_mark": {"anyOf": [ref("AssessmentMark"), {"type": "null"}]}, "grading_state": {"type": "string", "enum": ["ungraded", "graded", "missing", "absent", "excused", "late"]}, "feedback": {"type": ["string", "null"]}, "released_at": {"anyOf": [ref("DateTime"), {"type": "null"}]}, "revision": {"type": "integer", "minimum": 1}}, ["id", "student_id", "assessment_item_id", "total_mark", "grading_state", "feedback", "released_at", "revision"]),
    "SubmissionVersion": obj({"id": ref("Id"), "version_number": {"type": "integer", "minimum": 1}, "submitted_at": ref("DateTime"), "text_payload": {"type": ["string", "null"]}, "url_payload": {"type": ["string", "null"], "format": "uri"}, "attachment_ids": {"type": "array", "items": ref("Id")}}, ["id", "version_number", "submitted_at", "text_payload", "url_payload", "attachment_ids"]),
    "Submission": obj({"id": ref("Id"), "module_enrollment_id": ref("Id"), "assessment_item_id": ref("Id"), "state": {"type": "string"}, "versions": {"type": "array", "items": ref("SubmissionVersion")}}, ["id", "module_enrollment_id", "assessment_item_id", "state", "versions"]),
    "ResultSheet": obj({"id": ref("Id"), "module_offering_id": ref("Id"), "version": {"type": "integer", "minimum": 1}, "state": {"type": "string", "enum": ["draft", "submitted", "returned", "verified", "locked"]}, "revision": {"type": "integer", "minimum": 1}, "locked_at": {"anyOf": [ref("DateTime"), {"type": "null"}]}}, ["id", "module_offering_id", "version", "state", "revision", "locked_at"]),
    "FrozenResultItem": obj({"code": {"type": "string"}, "name": {"type": "string"}, "category": {"type": "string"}, "allocated": ref("AssessmentMark"), "obtained": ref("AssessmentMark"), "state": {"type": "string"}}, ["code", "name", "category", "allocated", "obtained", "state"]),
    "ResultSnapshot": obj({"id": ref("Id"), "result_sheet_id": ref("Id"), "student_id": ref("Id"), "module_enrollment_id": ref("Id"), "evidence_digest": {"type": "string", "pattern": "^[a-f0-9]{64}$"}, "created_at": ref("DateTime"), "publication_id": ref("Id"), "published_at": ref("DateTime"), "module_code": {"type": "string"}, "module_name": {"type": "string"}, "academic_year": {"type": "string"}, "term_number": {"type": "integer", "enum": [1, 2]}, "semester_number": {"type": "integer"}, "program_code": {"type": "string"}, "section_code": {"type": "string"}, "roll_number": {"type": "string"}, "obtained": ref("AssessmentMark"), "allocated": ref("AssessmentMark"), "items": {"type": "array", "items": ref("FrozenResultItem")}}, ["id", "result_sheet_id", "student_id", "module_enrollment_id", "evidence_digest", "created_at", "publication_id", "published_at", "module_code", "module_name", "academic_year", "term_number", "semester_number", "program_code", "section_code", "roll_number", "obtained", "allocated", "items"]),
    "Publication": obj({"id": ref("Id"), "term_id": ref("Id"), "scope_code": {"type": "string"}, "state": {"type": "string", "enum": ["prepared", "published"]}, "revision": {"type": "integer", "minimum": 1}, "published_at": {"anyOf": [ref("DateTime"), {"type": "null"}]}}, ["id", "term_id", "scope_code", "state", "revision", "published_at"]),
    "ImportRowIssue": obj({"sheet": {"type": "string"}, "row": {"type": "integer", "minimum": 1}, "field": {"type": ["string", "null"]}, "code": {"type": "string"}, "message": {"type": "string"}}, ["sheet", "row", "code", "message"]),
    "ImportCounts": obj({"accounts_created": {"type": "integer", "minimum": 0}, "student_profiles_created": {"type": "integer", "minimum": 0}, "lecturer_profiles_created": {"type": "integer", "minimum": 0}, "term_programs_created": {"type": "integer", "minimum": 0}, "term_programs_existing": {"type": "integer", "minimum": 0}, "term_program_semesters_created": {"type": "integer", "minimum": 0}, "term_program_semesters_existing": {"type": "integer", "minimum": 0}, "term_curriculum_modules_created": {"type": "integer", "minimum": 0}, "term_curriculum_modules_existing": {"type": "integer", "minimum": 0}, "placements_created": {"type": "integer", "minimum": 0}, "placements_updated": {"type": "integer", "minimum": 0}, "offerings_created": {"type": "integer", "minimum": 0}, "enrollments_created": {"type": "integer", "minimum": 0}, "assignments_created": {"type": "integer", "minimum": 0}}, ["accounts_created", "student_profiles_created", "lecturer_profiles_created", "term_programs_created", "term_programs_existing", "term_program_semesters_created", "term_program_semesters_existing", "term_curriculum_modules_created", "term_curriculum_modules_existing", "placements_created", "placements_updated", "offerings_created", "enrollments_created", "assignments_created"]),
    "ImportBatch": obj({"id": ref("Id"), "kind": {"type": "string"}, "term_id": {"anyOf": [ref("Id"), {"type": "null"}]}, "state": {"type": "string", "enum": ["previewed", "confirmed", "rejected", "expired"]}, "expires_at": ref("DateTime"), "base_revision": {"type": "integer", "minimum": 1}, "preview_digest": {"type": "string", "pattern": "^[a-f0-9]{64}$"}, "errors": {"type": "array", "items": ref("ImportRowIssue")}, "warnings": {"type": "array", "items": ref("ImportRowIssue")}, "proposed_counts": ref("ImportCounts")}, ["id", "kind", "term_id", "state", "expires_at", "base_revision", "preview_digest", "errors", "warnings", "proposed_counts"]),
    "Notification": obj({"id": ref("Id"), "event_type": {"type": "string"}, "title": {"type": "string"}, "body": {"type": "string"}, "created_at": ref("DateTime"), "read_at": {"anyOf": [ref("DateTime"), {"type": "null"}]}}, ["id", "event_type", "title", "body", "created_at", "read_at"]),
    "Target": obj({"id": ref("Id"), "scope": {"type": "string"}, "target_value": ref("DecimalString"), "revision": {"type": "integer", "minimum": 1}}, ["id", "scope", "target_value", "revision"]),
    "Receipt": obj({"id": ref("Id"), "state": {"type": "string"}, "created_at": ref("DateTime")}, ["id", "state", "created_at"]),
    "ModuleImportCounts": obj({"modules_created": {"type": "integer", "minimum": 0}, "modules_updated": {"type": "integer", "minimum": 0}, "modules_unchanged": {"type": "integer", "minimum": 0}}, ["modules_created", "modules_updated", "modules_unchanged"]),
    "ModuleImportRow": obj({"row": {"type": "integer", "minimum": 2}, "code": {"type": "string"}, "name": {"type": "string"}, "semester_number": {"type": "integer", "minimum": 1}, "action": {"type": "string", "enum": ["create", "update", "unchanged"]}, "current_name": {"type": ["string", "null"]}, "current_semester_number": {"type": ["integer", "null"], "minimum": 1}}, ["row", "code", "name", "semester_number", "action", "current_name", "current_semester_number"]),
    "ModuleImportBatch": obj({"id": ref("Id"), "state": {"type": "string", "enum": ["previewed", "confirmed", "expired"]}, "expires_at": ref("DateTime"), "preview_digest": {"type": "string", "pattern": "^[a-f0-9]{64}$"}, "errors": {"type": "array", "items": ref("ImportRowIssue")}, "proposed_counts": ref("ModuleImportCounts"), "rows": {"type": "array", "items": ref("ModuleImportRow")}}, ["id", "state", "expires_at", "preview_digest", "errors", "proposed_counts", "rows"]),
    "ModuleImportReceipt": obj({"id": ref("Id"), "confirmed_at": ref("DateTime"), "result_counts": ref("ModuleImportCounts")}, ["id", "confirmed_at", "result_counts"]),
    "PeopleImportCounts": obj({"accounts_created": {"type": "integer", "minimum": 0}, "student_profiles_created": {"type": "integer", "minimum": 0}, "lecturer_profiles_created": {"type": "integer", "minimum": 0}, "student_roles_added": {"type": "integer", "minimum": 0}, "lecturer_roles_added": {"type": "integer", "minimum": 0}, "placements_created": {"type": "integer", "minimum": 0}, "placements_updated": {"type": "integer", "minimum": 0}, "placements_unchanged": {"type": "integer", "minimum": 0}, "source_rows_deduplicated": {"type": "integer", "minimum": 0}}, ["accounts_created", "student_profiles_created", "lecturer_profiles_created", "student_roles_added", "lecturer_roles_added", "placements_created", "placements_updated", "placements_unchanged", "source_rows_deduplicated"]),
    "StudentPeopleImportRow": obj({"source_file": {"type": "string"}, "sheet": {"type": "string"}, "source_row": {"type": "integer", "minimum": 1}, "display_name": {"type": "string"}, "email": {"anyOf": [{"type": "string", "format": "email"}, {"type": "null"}]}, "profile_action": {"type": "string", "enum": ["create", "add_role_profile", "reuse"]}, "placement_action": {"type": "string", "enum": ["create", "update", "unchanged"]}, "program_code": {"type": "string"}, "semester_number": {"type": "integer", "minimum": 1}, "section_code": {"type": "string"}, "roll_number": {"type": "string"}}, ["source_file", "sheet", "source_row", "display_name", "email", "profile_action", "placement_action", "program_code", "semester_number", "section_code", "roll_number"]),
    "LecturerPeopleImportRow": obj({"source_file": {"type": "string"}, "sheet": {"type": "string"}, "source_row": {"type": "integer", "minimum": 1}, "lecturer_name": {"type": "string"}, "email": {"anyOf": [{"type": "string", "format": "email"}, {"type": "null"}]}, "profile_action": {"type": "string", "enum": ["create", "add_role_profile", "reuse"]}}, ["source_file", "sheet", "source_row", "lecturer_name", "email", "profile_action"]),
    "PeopleImportRow": {"oneOf": [ref("StudentPeopleImportRow"), ref("LecturerPeopleImportRow")]},
    "PeopleImportBatch": obj({"id": ref("Id"), "kind": {"type": "string", "enum": ["student_roll_call", "lecturer_timetable"]}, "term_id": {"anyOf": [ref("Id"), {"type": "null"}]}, "state": {"type": "string", "enum": ["previewed", "confirmed", "expired"]}, "expires_at": ref("DateTime"), "preview_digest": {"type": "string", "pattern": "^[a-f0-9]{64}$"}, "errors": {"type": "array", "items": ref("ImportRowIssue")}, "warnings": {"type": "array", "items": ref("ImportRowIssue")}, "proposed_counts": ref("PeopleImportCounts"), "rows": {"type": "array", "items": ref("PeopleImportRow")}}, ["id", "kind", "term_id", "state", "expires_at", "preview_digest", "errors", "warnings", "proposed_counts", "rows"]),
    "PeopleImportReceipt": obj({"id": ref("Id"), "confirmed_at": ref("DateTime"), "result_counts": ref("PeopleImportCounts")}, ["id", "confirmed_at", "result_counts"]),
    "AssessmentImportCounts": obj({"plans_created": {"type": "integer", "minimum": 0}, "plans_updated": {"type": "integer", "minimum": 0}, "plans_unchanged": {"type": "integer", "minimum": 0}, "plan_categories_written": {"type": "integer", "minimum": 0}, "items_created": {"type": "integer", "minimum": 0}, "items_updated": {"type": "integer", "minimum": 0}, "items_unchanged": {"type": "integer", "minimum": 0}}, ["plans_created", "plans_updated", "plans_unchanged", "plan_categories_written", "items_created", "items_updated", "items_unchanged"]),
    "AssessmentImportRow": obj({"source_file": {"type": "string"}, "sheet": {"type": "string"}, "row": {"type": "integer", "minimum": 2}, "record_type": {"type": "string", "enum": ["plan", "category", "item"]}, "program_code": {"type": "string"}, "semester_number": {"type": "integer", "minimum": 1}, "module_code": {"type": "string"}, "section_code": {"type": ["string", "null"]}, "category_code": {"type": ["string", "null"]}, "item_code": {"type": ["string", "null"]}, "item_name": {"type": ["string", "null"]}, "total_mark": {"anyOf": [ref("AssessmentMark"), {"type": "null"}]}, "allocated_marks": {"anyOf": [ref("AssessmentMark"), {"type": "null"}]}, "distributed_mark": {"anyOf": [ref("AssessmentMark"), {"type": "null"}]}, "mode_code": {"type": ["string", "null"], "enum": ["online", "in_person", "hybrid", None]}, "scheduled_start_at": {"anyOf": [ref("DateTime"), {"type": "null"}]}, "scheduled_end_at": {"anyOf": [ref("DateTime"), {"type": "null"}]}, "opens_at": {"anyOf": [ref("DateTime"), {"type": "null"}]}, "closes_at": {"anyOf": [ref("DateTime"), {"type": "null"}]}, "position": {"type": ["integer", "null"], "minimum": 1}, "action": {"type": "string", "enum": ["create", "update", "unchanged"]}}, ["source_file", "sheet", "row", "record_type", "program_code", "semester_number", "module_code", "section_code", "category_code", "item_code", "item_name", "total_mark", "allocated_marks", "distributed_mark", "mode_code", "scheduled_start_at", "scheduled_end_at", "opens_at", "closes_at", "position", "action"]),
    "AssessmentImportBatch": obj({"id": ref("Id"), "term_id": ref("Id"), "state": {"type": "string", "enum": ["previewed", "confirmed", "expired"]}, "expires_at": ref("DateTime"), "base_revision": {"type": "integer", "minimum": 1}, "preview_digest": {"type": "string", "pattern": "^[a-f0-9]{64}$"}, "errors": {"type": "array", "items": ref("ImportRowIssue")}, "warnings": {"type": "array", "items": ref("ImportRowIssue")}, "proposed_counts": ref("AssessmentImportCounts"), "rows": {"type": "array", "items": ref("AssessmentImportRow")}}, ["id", "term_id", "state", "expires_at", "base_revision", "preview_digest", "errors", "warnings", "proposed_counts", "rows"]),
    "AssessmentImportReceipt": obj({"id": ref("Id"), "confirmed_at": ref("DateTime"), "result_counts": ref("AssessmentImportCounts")}, ["id", "confirmed_at", "result_counts"]),
})

for name in ["AcademicYear", "Term", "Program", "ProgramSemester", "TermProgram", "TermProgramSemester", "TermCurriculumModule", "Module", "CurriculumModule", "TermPlacement", "ModuleOffering", "ModuleEnrollment", "TeachingAssignment", "AssessmentCategory", "AssessmentPlan", "AssessmentItem", "StudentAssessment", "Submission", "ResultSheet", "ResultSnapshot", "Publication", "ImportBatch", "ModuleImportBatch", "PeopleImportBatch", "AssessmentImportBatch", "Notification", "Target", "Account", "Student", "Lecturer", "Receipt", "PlanCategory", "AssessmentExtension", "BulkMarkResult", "CsrfToken"]:
    S[f"Page{name}"] = obj({"results": {"type": "array", "items": ref(name)}, "page": ref("Page")}, ["results", "page"])
    S[f"Data{name}"] = obj({"data": ref(name)}, ["data"])
    S[f"DataPage{name}"] = obj({"data": ref(f"Page{name}")}, ["data"])
S["DataReceipt"] = obj({"data": ref("Receipt")}, ["data"])
S["DataProgramSemesterBulkResult"] = obj({"data": ref("ProgramSemesterBulkResult")}, ["data"])
S["DataTermCurriculumModuleBulkResult"] = obj({"data": ref("TermCurriculumModuleBulkResult")}, ["data"])
S["DataModuleImportReceipt"] = obj({"data": ref("ModuleImportReceipt")}, ["data"])
S["DataPeopleImportReceipt"] = obj({"data": ref("PeopleImportReceipt")}, ["data"])
S["DataAssessmentImportReceipt"] = obj({"data": ref("AssessmentImportReceipt")}, ["data"])
S["DataSubmission"] = obj({"data": ref("Submission")}, ["data"])
S["DataSnapshotList"] = obj({"data": {"type": "array", "items": ref("ResultSnapshot")}}, ["data"])
S["DataObject"] = obj({"data": {"type": "object", "additionalProperties": True}}, ["data"])
S["DataPageObject"] = obj({"data": obj({"results": {"type": "array", "items": {"type": "object", "additionalProperties": True}}, "page": ref("Page")}, ["results", "page"])}, ["data"])
S["LoginResponse"] = obj({"data": obj({"account": ref("Account"), "active_role": ref("RoleCode"), "access_token": {"type": ["string", "null"]}, "refresh_token": {"type": ["string", "null"]}, "expires_in": {"type": ["integer", "null"], "minimum": 1}, "password_change_required": {"type": "boolean"}}, ["account", "active_role", "access_token", "refresh_token", "expires_in", "password_change_required"])}, ["data"])
S["DataLoginResponse"] = ref("LoginResponse")
S["RefreshResponse"] = obj({"data": obj({"access_token": {"type": ["string", "null"]}, "refresh_token": {"type": ["string", "null"]}, "expires_in": {"type": ["integer", "null"], "minimum": 1}}, ["access_token", "refresh_token", "expires_in"])}, ["data"])
S["DataRefreshResponse"] = ref("RefreshResponse")

paths: dict[str, Any] = {}
ops: list[dict[str, Any]] = []


def add(method: str, path: str, op_id: str, summary: str, roles: list[str], response: str = "Receipt", *, status: int = 200, request: str | None = None, request_media: str = "application/json", page: bool = False, query: list[tuple[str, str, bool]] | None = None, idem: bool = False, revision: bool = False, public: bool = False, binary: str | None = None, gates: list[str] | None = None) -> None:
    operation: dict[str, Any] = {"operationId": op_id, "summary": summary, "tags": [op_id.split("_")[0].title()], "description": "Allowed roles: " + (", ".join(roles) if roles else "public; authenticated authorization is not required"), "x-allowed-roles": roles}
    if path.startswith("/me/"):
        operation["x-object-scope"] = "current_authenticated_account_only"
    elif "/module-offerings/" in path and path.endswith("/assessment-items"):
        operation["x-object-scope"] = "administrators_and_student_affairs_may_read_all_offerings; assigned_lecturers_may_read_offerings_for_the_same_term_and_curriculum_module_but_write_only_their_assigned_offering; students_may_read_published_items_for_their_own_enrolled_offering"
    elif "/module-offerings/" in path or path == "/module-offerings":
        operation["x-object-scope"] = "offering_scope_and_assignment_checked_before_pagination_or_detail_response"
    elif path.startswith("/assessment-plans"):
        operation["x-object-scope"] = "administrators_and_student_affairs_may_read_all_plans; lecturers_may_access_plans_for_their_assigned_offerings_in_the_same_term_and_curriculum_module"
    elif path.startswith("/assessment-items/") or path.startswith("/submissions/") or path.startswith("/submission-versions/") or path.startswith("/attachments/"):
        operation["x-object-scope"] = "student_ownership_or_assigned_offering_checked_before_data_access"
    if gates:
        operation["x-open-decision-gates"] = gates
    params: list[dict[str, Any]] = []
    for match in re.finditer(r"\{([^}]+)\}", path):
        params.append({"name": match.group(1), "in": "path", "required": True, "schema": {"type": "string"}})
    if page:
        params += [
            {"name": "page", "in": "query", "required": False, "schema": {"type": "integer", "minimum": 1, "default": 1}},
            {"name": "page_size", "in": "query", "required": False, "schema": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20}},
        ]
        if "search" not in [p[0] for p in (query or [])]:
            params.append({"name": "search", "in": "query", "required": False, "schema": {"type": "string", "maxLength": 200}})
    for name, typ, required in query or []:
        schema: dict[str, Any] = {"type": typ}
        if typ == "string": schema["maxLength"] = 200
        if typ == "integer": schema["minimum"] = 1
        params.append({"name": name, "in": "query", "required": required, "schema": schema})
    if revision:
        params.append({"name": "If-Match", "in": "header", "required": True, "description": "Current quoted resource revision. Terms use setup_revision; other resources use revision. Stale revisions return 409.", "schema": {"type": "string", "pattern": '^"[1-9][0-9]*"$'}})
    if idem:
        params.append({"name": "Idempotency-Key", "in": "header", "required": True, "schema": {"type": "string", "minLength": 16, "maxLength": 128}})
    if method in {"post", "put", "patch", "delete"} and not public:
        params.append({"name": "X-CSRFToken", "in": "header", "required": False, "description": "Required when authenticated with the browser session cookie; not used with bearer tokens.", "schema": {"type": "string"}})
    if params:
        operation["parameters"] = params
    operation["security"] = [] if public else [{"bearerAuth": []}, {"sessionCookie": []}]
    if request:
        operation["requestBody"] = {"required": True, "content": {request_media: {"schema": ref(request)}}}
    if binary:
        success = {"description": "Authorized file response", "content": {binary: {"schema": {"type": "string", "format": "binary"}}}}
    elif status == 204:
        success = {"description": "State transition completed; no response body."}
    else:
        schema_name = f"DataPage{response}" if page else f"Data{response}"
        if schema_name not in S:
            schema_name = "DataPageObject" if page else "DataObject"
        success = {"description": "Successful response", "content": {"application/json": {"schema": ref(schema_name)}}}
    operation["responses"] = {str(status): success}
    for code, desc in [("400", "Validation failed"), ("401", "Authentication required or invalid"), ("403", "Role or object permission denied"), ("404", "Object missing or outside caller scope"), ("409", "State, revision or idempotency conflict"), ("413", "Request or file exceeds the documented limit"), ("415", "Unsupported media type"), ("429", "Rate limit exceeded"), ("503", "Required dependency unavailable")]:
        operation["responses"][code] = {"description": desc, "content": {"application/json": {"schema": ref("ErrorEnvelope")}}}
    paths.setdefault(path, {})[method] = operation
    ops.append({"method": method.upper(), "path": path, "operationId": op_id, "summary": summary, "roles": roles})


ALL = ["administrator", "student_affairs", "lecturer", "student"]
ADMIN = ["administrator"]
STAFF = ["administrator", "student_affairs"]
TEACHER = ["lecturer"]
AUTH = ["administrator", "student_affairs", "lecturer", "student"]

# Authentication and account self-service.
add("get", "/auth/csrf-token", "auth_get_csrf_token", "Initialize a browser CSRF token", [], "CsrfToken", public=True)
add("post", "/auth/login", "auth_login", "Create native bearer or browser session", [], "LoginResponse", status=200, request="LoginRequest", public=True)
paths["/auth/login"]["post"]["description"] += " Login identifiers are normalized email addresses. Imported accounts must change their email-initial password; password_change_required is true until that succeeds."
add("post", "/me/password", "auth_change_password", "Change the current account password", AUTH, "Receipt", request="PasswordChangeRequest")
add("post", "/auth/refresh", "auth_refresh", "Refresh native bearer or browser session", [], "RefreshResponse", status=200, request="RefreshRequest", public=True)
add("post", "/auth/logout", "auth_logout", "Revoke the current session", [], "Receipt", status=204, public=True)
add("post", "/auth/password-reset-requests", "auth_request_password_reset", "Request password recovery with a non-enumerating receipt", [], "Receipt", request="PasswordResetRequest", public=True, gates=["U07"])
add("post", "/auth/password-reset-confirmations", "auth_confirm_password_reset", "Confirm a password reset and revoke active sessions", [], "Receipt", request="PasswordResetConfirmRequest", public=True, gates=["U07"])
add("get", "/me", "accounts_get_me", "Read the current account and active role context", AUTH, "Account")
add("patch", "/me/preferences", "accounts_patch_my_preferences", "Update personal preferences", AUTH, "Receipt", status=200, request="PreferencesRequest", revision=True)
add("get", "/users", "accounts_list_users", "List accounts", ADMIN, "Account", page=True, query=[("role", "string", False), ("is_active", "boolean", False)])
add("post", "/users", "accounts_create_user", "Create an account and profile", ADMIN, "Account", status=201, request="UserCreateRequest", idem=True)
add("get", "/users/{user_id}", "accounts_get_user", "Read an account", ADMIN, "Account")
add("patch", "/users/{user_id}", "accounts_update_user", "Update an account", ADMIN, "Account", request="UserPatchRequest", revision=True)
add("post", "/users/{user_id}/activate", "accounts_activate_user", "Activate an account", ADMIN, "Receipt", status=200, request="ReasonRequest", idem=True, revision=True)
add("post", "/users/{user_id}/deactivate", "accounts_deactivate_user", "Deactivate an account", ADMIN, "Receipt", status=200, request="ReasonRequest", idem=True, revision=True)

# Academic catalog and term placement.
for name, path, schema in [("academic_years", "/academic-years", "AcademicYear"), ("programs", "/programs", "Program"), ("program_semesters", "/program-semesters", "ProgramSemester"), ("modules", "/modules", "Module"), ("curriculum_modules", "/curriculum-modules", "CurriculumModule")]:
    roles = ADMIN if name != "program_semesters" else ADMIN
    add("get", path, f"academics_list_{name}", f"List {name.replace('_', ' ')}", STAFF, schema, page=True)
    add("post", path, f"academics_create_{name[:-1]}", f"Create {name.replace('_', ' ').rstrip('s')}", roles, schema, status=201, request=f"{schema}Write", idem=True)
    add("get", f"{path}/{{resource_id}}", f"academics_get_{name[:-1]}", f"Read {name.replace('_', ' ').rstrip('s')}", STAFF, schema)
    patch_request = "ModulePatchRequest" if name == "modules" else f"{schema}Write"
    add("patch", f"{path}/{{resource_id}}", f"academics_update_{name[:-1]}", f"Update {name.replace('_', ' ').rstrip('s')}", roles, schema, request=patch_request, revision=True)
add("get", "/terms", "academics_list_terms", "List terms", STAFF, "Term", page=True, query=[("academic_year_id", "string", False)])
add("post", "/terms", "academics_create_term", "Create a term", ADMIN, "Term", status=201, request="TermWrite", idem=True)
add("get", "/terms/{term_id}", "academics_get_term", "Read a term", STAFF, "Term")
add("patch", "/terms/{term_id}", "academics_update_term", "Update a term", ADMIN, "Term", request="TermWrite", revision=True)
add("post", "/program-semesters/bulk", "academics_bulk_create_program_semesters", "Create selected semesters for one program", ADMIN, "ProgramSemesterBulkResult", status=201, request="ProgramSemesterBulkRequest", idem=True)
paths["/program-semesters/bulk"]["post"]["description"] += " Atomic. Existing rows, including inactive rows, are returned in skipped_existing and are not changed; newly created rows are active. Repeating an Idempotency-Key replays the first response."
for name, path, schema, parent_query, request_schema in [
    ("term_programs", "/term-programs", "TermProgram", "term_id", "TermProgramWrite"),
    ("term_program_semesters", "/term-program-semesters", "TermProgramSemester", "term_program_id", "TermProgramSemesterWrite"),
    ("term_curriculum_modules", "/term-curriculum-modules", "TermCurriculumModule", "term_program_semester_id", "TermCurriculumModuleWrite"),
]:
    singular = name[:-1].replace("_", " ")
    add("get", path, f"academics_list_{name}", f"List term-scoped {name.replace('_', ' ')}", STAFF, schema, page=True, query=[(parent_query, "string", True)])
    add("post", path, f"academics_create_{name[:-1]}", f"Add a {singular} to term setup", ADMIN, schema, status=201, request=request_schema, idem=True)
    add("patch", f"{path}/{{resource_id}}", f"academics_update_{name[:-1]}", f"Archive or restore a term-scoped {singular}", ADMIN, schema, request="TermSetupStatusWrite", revision=True)
    paths[path]["post"]["description"] += " Existing relationships are rejected; inactive parent records and archived Terms are not writable."
    paths[f"{path}/{{resource_id}}" ]["patch"]["description"] += " This changes is_active. Archived Terms are read-only, and restoring a row requires active parent links."
add("post", "/term-curriculum-modules/bulk", "academics_bulk_create_term_curriculum_modules", "Add selected active curriculum modules to term setup", ADMIN, "TermCurriculumModuleBulkResult", status=201, request="TermCurriculumModuleBulkRequest", idem=True)
paths["/term-curriculum-modules/bulk"]["post"]["description"] += " Atomic. The selected term semester and every global curriculum mapping must be active and belong to the same program semester. Existing links, including inactive links, are returned in skipped_existing and are not reactivated. Repeating an Idempotency-Key replays the first response."
add("get", "/students", "academics_list_students", "List student profiles", STAFF, "Student", page=True)
add("get", "/lecturers", "academics_list_lecturers", "List lecturer profiles", STAFF, "Lecturer", page=True)
add("get", "/term-placements", "academics_list_term_placements", "List term-specific student placements", STAFF, "TermPlacement", page=True, query=[("term_id", "string", True), ("program_id", "string", False), ("semester_number", "integer", False), ("section_code", "string", False)])
add("post", "/term-placements", "academics_create_term_placement", "Record a term-specific placement", ADMIN, "TermPlacement", status=201, request="TermPlacementWrite", idem=True, gates=["U06"])
paths["/term-placements"]["post"]["description"] += " The selected Term must have an active TermProgram and matching TermProgramSemester. New roster enrollment is derived only from active TermCurriculumModule links in that term. Archived terms reject placement changes."
add("get", "/term-placements/{placement_id}", "academics_get_term_placement", "Read a term placement", STAFF, "TermPlacement")
add("post", "/term-placements/{placement_id}/corrections", "academics_correct_term_placement", "Apply an audited placement correction", ADMIN, "TermPlacement", status=200, request="PlacementCorrectionRequest", idem=True, revision=True, gates=["U06"])

# Offerings and teaching assignments.
add("get", "/module-offerings", "teaching_list_module_offerings", "List scoped module offerings", STAFF + TEACHER, "ModuleOffering", page=True, query=[("term_id", "string", False), ("program_id", "string", False), ("semester_number", "integer", False), ("section_code", "string", False)])
add("get", "/me/offerings", "teaching_list_my_offerings", "List offerings assigned to the current lecturer", TEACHER, "ModuleOffering", page=True)
add("get", "/module-offerings/{offering_id}/roster", "teaching_get_roster", "Read an offering roster", STAFF + TEACHER, "ModuleEnrollment", page=True, query=[("search", "string", False)])
add("post", "/module-offerings/{offering_id}/assignments", "teaching_create_assignment", "Assign a responsible lecturer", ADMIN, "TeachingAssignment", status=201, request="AssignmentWrite", idem=True)
add("post", "/teaching-assignments/{assignment_id}/end", "teaching_end_assignment", "End a teaching assignment", ADMIN, "TeachingAssignment", request="ReasonRequest", revision=True, idem=True)
add("get", "/module-offerings/{offering_id}/assignments", "teaching_list_assignments", "Read assignment history", STAFF + TEACHER, "TeachingAssignment", page=True)

# Atomic workbook setup import.
add("get", "/academic-imports/template", "imports_get_academic_template", "Download the versioned term setup workbook", STAFF, "Receipt", query=[("academic_year_id", "string", True), ("term_number", "integer", True)], binary="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
add("post", "/academic-imports/previews", "imports_preview_academic_workbook", "Validate and stage a term setup workbook", STAFF, "ImportBatch", status=201, request="ImportPreviewRequest", request_media="multipart/form-data", idem=True)
paths["/academic-imports/previews"]["post"]["description"] += " Accepts workbook template v1.1. Preview has no account or academic side effects; all writes are staged until confirmation."
paths["/academic-imports/previews"]["post"]["description"] += " Proposed term programs and semesters come from explicit Placements and ModuleAssignments rows; proposed TermCurriculumModules come only from explicit ModuleAssignments rows. Archived terms and inactive existing scope links are rejected."
add("get", "/academic-imports/{batch_id}", "imports_get_academic_batch", "Read an import preview or receipt", STAFF, "ImportBatch")
add("post", "/academic-imports/{batch_id}/confirm", "imports_confirm_academic_batch", "Atomically confirm a current import preview", STAFF, "Receipt", request="ImportConfirmRequest", idem=True, revision=True)
paths["/academic-imports/{batch_id}/confirm"]["post"]["description"] += " Confirmation creates the missing term-scoped links in the same transaction as placements and teaching assignments. Omitted associations remain unchanged; no links are copied from another term."
add("get", "/terms/{term_id}/import-history", "imports_list_term_history", "Read term import history", STAFF, "ImportBatch", page=True)
add("post", "/module-import-previews", "imports_preview_module_catalog", "Validate and stage a module catalog workbook", ADMIN, "ModuleImportBatch", status=201, request="ModuleImportPreviewRequest", request_media="multipart/form-data", idem=True)
add("get", "/module-import-previews", "imports_list_module_catalog_previews", "Read module catalog import history", ADMIN, "ModuleImportBatch", page=True)
add("get", "/module-import-previews/{batch_id}", "imports_get_module_catalog_preview", "Read a module catalog preview", ADMIN, "ModuleImportBatch")
add("post", "/module-import-previews/{batch_id}/confirm", "imports_confirm_module_catalog", "Atomically confirm a current module catalog preview", ADMIN, "ModuleImportReceipt", request="ModuleImportConfirmRequest", idem=True)
add("post", "/people-import-previews", "imports_preview_people_workbook", "Validate and stage roll-call or timetable people data", ADMIN, "PeopleImportBatch", status=201, request="PeopleImportPreviewRequest", request_media="multipart/form-data", idem=True)
paths["/people-import-previews"]["post"]["description"] += " Send kind=student_roll_call with 1–20 .xlsx files and term_id, or kind=lecturer_timetable with exactly one .xls file and no term_id. Each file is at most 10 MiB; student uploads are at most 50 MiB total. Student rows are read from row 8 after the class heading in A5 and headers in row 6; roll prefix/suffix/name are columns B/C/D. Lecturer names come from timetable summary columns A/B/F. Optional StudentEmails or LecturerEmails sheets map normalized names/placements to email. A first import may allocate email placeholders only when no identity for that kind already exists; subsequent imports require complete mappings. Preview writes nothing; confirmation only writes accounts, role/profile links and student term placements. It never changes modules, offerings or teaching assignments."
add("get", "/people-import-previews", "imports_list_people_workbooks", "Read people import preview history", ADMIN, "PeopleImportBatch", page=True, query=[("kind", "string", False)])
add("get", "/people-import-previews/{batch_id}", "imports_get_people_workbook", "Read a people import preview", ADMIN, "PeopleImportBatch")
add("post", "/people-import-previews/{batch_id}/confirm", "imports_confirm_people_workbook", "Atomically confirm a current people import preview", ADMIN, "PeopleImportReceipt", request="ModuleImportConfirmRequest", idem=True)

# Assessment planning and items.
add("get", "/assessment-categories", "assessments_list_categories", "List assessment catalog categories", STAFF + TEACHER, "AssessmentCategory", page=True)
add("post", "/assessment-categories", "assessments_create_category", "Create an assessment category", ADMIN, "AssessmentCategory", status=201, request="AssessmentCategoryWrite", idem=True)
add("patch", "/assessment-categories/{category_id}", "assessments_update_category_status", "Activate or deactivate an assessment category", ADMIN, "AssessmentCategory", request="AssessmentCategoryStatusWrite", revision=True)
add("get", "/assessment-plans", "assessments_list_plans", "List plans visible to the caller", STAFF + TEACHER, "AssessmentPlan", page=True, query=[("term_id", "string", False), ("curriculum_module_id", "string", False)])
add("post", "/assessment-plans", "assessments_create_plan", "Create a shared draft plan for a term and curriculum module", ADMIN + TEACHER, "AssessmentPlan", status=201, request="AssessmentPlanWrite", idem=True)
add("get", "/assessment-plans/{plan_id}", "assessments_get_plan", "Read an assessment plan", STAFF + TEACHER, "AssessmentPlan")
add("patch", "/assessment-plans/{plan_id}", "assessments_update_plan", "Update a shared draft assessment plan", ADMIN + TEACHER, "AssessmentPlan", request="AssessmentPlanWrite", revision=True)
add("put", "/assessment-plans/{plan_id}/categories", "assessments_replace_plan_categories", "Replace draft plan category allocations", ADMIN + TEACHER, "AssessmentPlan", request="PlanCategoriesRequest", revision=True)
add("get", "/assessment-plans/{plan_id}/categories", "assessments_list_plan_categories", "Read plan category allocations", STAFF + TEACHER, "PlanCategory", page=True)
add("post", "/assessment-plans/{plan_id}/activate", "assessments_activate_plan", "Activate a complete shared plan", ADMIN, "AssessmentPlan", request="RevisionActionRequest", revision=True, idem=True)
add("get", "/module-offerings/{offering_id}/assessment-items", "assessments_list_items", "List offering assessment items", STAFF + TEACHER + ["student"], "AssessmentItem", page=True)
add("post", "/module-offerings/{offering_id}/assessment-items", "assessments_create_item", "Create a draft assessment item for an offering", ADMIN + TEACHER, "AssessmentItem", status=201, request="AssessmentItemWrite", idem=True)
add("get", "/assessment-items/{item_id}", "assessments_get_item", "Read an assessment item", STAFF + TEACHER + ["student"], "AssessmentItem")
add("patch", "/assessment-items/{item_id}", "assessments_update_item", "Update a draft assessment item", ADMIN + TEACHER, "AssessmentItem", request="AssessmentItemWrite", revision=True)
add("post", "/assessment-items/{item_id}/publish", "assessments_publish_item", "Publish an assessment item", ADMIN + TEACHER, "AssessmentItem", request="RevisionActionRequest", revision=True, idem=True)
add("post", "/assessment-items/{item_id}/cancel", "assessments_cancel_item", "Cancel an assessment item when protected work permits", ADMIN + TEACHER, "AssessmentItem", request="ReasonRequest", revision=True, idem=True)
add("get", "/terms/{term_id}/assessment-import-template", "assessments_download_import_template", "Download an assessment-only term setup workbook", STAFF, "Receipt", binary="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
add("post", "/assessment-import-previews", "assessments_preview_import", "Validate an assessment setup workbook", STAFF, "AssessmentImportBatch", status=201, request="AssessmentImportPreviewRequest", request_media="multipart/form-data", idem=True)
add("post", "/assessment-import-previews/{batch_id}/confirm", "assessments_confirm_import", "Atomically confirm assessment setup", STAFF, "AssessmentImportReceipt", request="AssessmentImportConfirmRequest", idem=True)
paths["/assessment-categories"]["post"]["description"] += " Category codes are normalized to uppercase and are unique. New categories are active. Only Administrators can create catalog categories."
paths["/assessment-categories/{category_id}"]["patch"]["description"] += " The category code and name remain stable after creation. Deactivation prevents new plan allocations and does not remove existing allocation evidence."
paths["/assessment-plans"]["get"]["description"] += " Plans are unique by term and curriculum module. Administrators and Student Affairs can list all plans. Lecturers see plans for modules where they have an active offering assignment."
paths["/assessment-plans"]["post"]["description"] += " One shared plan covers every section offering for the selected curriculum module in the term. A plan total must be greater than zero and at most 100.00. Assigned co-teachers may manage draft plans; an Administrator activates a plan."
paths["/assessment-plans/{plan_id}"]["patch"]["description"] += " The complete mutable plan fields are required. Only draft plans can change. A plan category allocation set must exactly equal the plan total before activation."
paths["/assessment-plans/{plan_id}/categories"]["put"]["description"] += " Replaces the complete category allocation set on a draft plan. Each allocation is positive, uses at most two decimal places, and the total must equal the plan total before activation."
paths["/assessment-plans/{plan_id}/activate"]["post"]["description"] += " Activation requires at least one active category and an exact positive allocation sum equal to total_mark. A plan can be activated once."
paths["/module-offerings/{offering_id}/assessment-items"]["get"]["description"] += " Students see published items only when actively enrolled in the offering. Assigned lecturers may view items for other section offerings of the same term and curriculum module."
paths["/module-offerings/{offering_id}/assessment-items"]["post"]["description"] += " The selected offering must belong to a draft or active plan. The plan category must belong to that plan. An assigned lecturer may create items only for their own offering. Matching item codes across sections must keep the same name, category, and allocated marks. Dates and mode may vary."
paths["/assessment-items/{item_id}"]["patch"]["description"] += " Only draft items may change. An assigned lecturer may update an item only in their own offering. Matching item codes across sections must keep the same name, category, and allocated marks."
paths["/assessment-items/{item_id}/publish"]["post"]["description"] += " Publishing requires the parent plan to be active, a valid item allocation, and a matching structure across sections for any existing matching item code."
paths["/assessment-items/{item_id}/cancel"]["post"]["description"] += " Cancellation is rejected when protected submissions or grade evidence exist."
paths["/terms/{term_id}/assessment-import-template"]["get"]["description"] += " The workbook contains clean AssessmentPlans, PlanCategories and AssessmentItems sheets. Program and semester columns disambiguate curriculum-module codes."
paths["/assessment-import-previews"]["post"]["description"] += " Accepts one .xlsx workbook up to 10 MiB. Preview writes no academic data. The workbook must contain the documented AssessmentPlans, PlanCategories and AssessmentItems sheets and resolve through active term mappings."
paths["/assessment-import-previews/{batch_id}/confirm"]["post"]["description"] += " Confirmation is atomic and idempotent. It rechecks the preview digest, term assessment revision, active mapping scope and permissions. Any invalid or stale row applies no writes."

# Student submissions and private attachments.
add("get", "/me/tasks", "submissions_list_my_tasks", "List the current student's available tasks", ["student"], "AssessmentItem", page=True)
paths["/me/tasks"]["get"]["description"] += " For a student with an extension, closes_at is that student's revised effective deadline; otherwise it is the item's scheduled close."
add("get", "/me/submissions", "submissions_list_my_submissions", "Read the current student’s own versioned submissions, including historical records", ["student"], "Submission", page=True)
add("get", "/assessment-items/{item_id}/submissions", "submissions_list_item_submissions", "List submissions for an assigned item", STAFF + TEACHER, "Submission", page=True)
add("post", "/assessment-items/{item_id}/submissions", "submissions_create_submission", "Create a submission version", ["student"], "Submission", status=201, request="SubmissionWrite", idem=True)
paths["/assessment-items/{item_id}/submissions"]["post"]["description"] += " Until U07 approves private file handling, attachment_ids must be an empty array; text and URL payloads are supported."
add("get", "/submissions/{submission_id}/versions", "submissions_list_versions", "Read immutable submission versions", AUTH, "SubmissionVersion", page=True)
add("post", "/submission-versions/{version_id}/attachments", "submissions_create_attachment", "Upload a private attachment to a submission version", ["student"], "Receipt", status=201, request="AttachmentUploadRequest", request_media="multipart/form-data", idem=True, gates=["U07"])
add("get", "/attachments/{attachment_id}/download", "submissions_download_attachment", "Download a private authorized attachment", AUTH, "Receipt", binary="application/octet-stream")
add("get", "/assessment-items/{item_id}/extensions", "submissions_list_extensions", "List audited deadline extensions for an assigned item", STAFF + TEACHER, "AssessmentExtension", page=True)
add("post", "/assessment-items/{item_id}/extensions", "submissions_create_extension", "Grant a scoped deadline extension", STAFF + TEACHER, "Receipt", request="ExtensionWrite", idem=True)
add("patch", "/assessment-extensions/{extension_id}", "submissions_update_extension", "Update a scoped deadline extension", STAFF + TEACHER, "AssessmentExtension", request="ExtensionWrite", revision=True)
paths["/assessment-items/{item_id}/extensions"]["post"]["description"] += " An assigned lecturer may grant late access to one currently enrolled student by setting a future revised deadline later than the item's original close. Only one extension exists for each student/item; PATCH revises it. The audited record stores the student, item, revised deadline, reason and granting actor, retained with the term assessment record. No automatic late penalty is applied. Private uploads remain gated by U07."
paths["/assessment-extensions/{extension_id}"]["patch"]["description"] += " The student and assessment item scope cannot change. A revised deadline must be in the future and after the item's original close. If-Match protects the extension revision. No automatic late penalty is applied."

# Marks and result review.
add("get", "/assessment-items/{item_id}/markbook", "marking_get_markbook", "Read a scoped markbook", STAFF + TEACHER, "StudentAssessment", page=True, query=[("search", "string", False)])
add("put", "/assessment-items/{item_id}/marks", "marking_write_marks", "Atomically write direct item marks", TEACHER, "BulkMarkResult", request="BulkMarksRequest", idem=True, revision=True, gates=["U04", "U05"])
add("post", "/assessment-items/{item_id}/marks/release", "marking_release_marks", "Release marks and feedback to students", TEACHER, "Receipt", request="RevisionActionRequest", idem=True, revision=True, gates=["U04", "U05", "U07"])
add("get", "/module-offerings/{offering_id}/markbook-template", "marking_get_template", "Download a scoped markbook template", TEACHER, "Receipt", binary="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
add("post", "/mark-import-previews", "marking_preview_import", "Validate a lecturer-scoped mark workbook", TEACHER, "ImportBatch", status=201, request="MarkImportPreviewRequest", request_media="multipart/form-data", idem=True, gates=["U04", "U05"])
add("post", "/mark-import-previews/{batch_id}/confirm", "marking_confirm_import", "Atomically confirm a current mark preview", TEACHER, "Receipt", request="ImportConfirmRequest", revision=True, idem=True)
add("get", "/me/marks", "marking_list_my_marks", "Read only the current student's released marks", ["student"], "StudentAssessment", page=True)
add("get", "/module-offerings/{offering_id}/result-sheets", "results_list_sheets", "List offering result sheets", STAFF + TEACHER, "ResultSheet", page=True)
add("post", "/module-offerings/{offering_id}/result-sheets", "results_create_sheet", "Create an offering result sheet", TEACHER, "ResultSheet", status=201, idem=True, gates=["U04", "U05", "U06"])
for action, roles in [("submit", TEACHER), ("return", STAFF), ("verify", STAFF), ("lock", STAFF)]:
    add("post", f"/result-sheets/{{sheet_id}}/{action}", f"results_{action}_sheet", f"{action.title()} a result sheet", roles, "ResultSheet", request="RevisionActionRequest", revision=True, idem=True, gates=["U04", "U05", "U06"] if action in {"submit", "verify", "lock"} else ["U06"] if action == "return" else None)
add("get", "/publications", "results_list_publications", "List prepared and published manifests for authorized staff", STAFF, "Publication", page=True)
add("post", "/publications/previews", "results_prepare_publication", "Prepare an explicit publication manifest from locked snapshots", STAFF, "Publication", status=201, request="PublicationPrepareRequest", idem=True)
add("get", "/publications/{publication_id}", "results_get_publication", "Read a publication manifest", STAFF, "Publication")
add("post", "/publications/{publication_id}/publish", "results_publish", "Publish an approved manifest explicitly", STAFF, "Publication", request="RevisionActionRequest", revision=True, idem=True, gates=["U06"])
add("get", "/publications/{publication_id}/exports", "results_export_publication", "Export the frozen published report", STAFF, "Receipt", query=[("format", "string", True)], binary="application/octet-stream")
add("get", "/me/results", "results_list_my_results", "Read the current student's published results", ["student"], "ResultSnapshot", page=True)

# Analytics, targets and notifications.
add("get", "/me/progress", "analytics_get_my_progress", "Read deterministic progress from released marks", ["student"], "DataObject", query=[("offering_id", "string", False)])
add("get", "/me/history", "analytics_get_my_history", "Read the current student's academic and assessment history", ["student"], "TermPlacement", page=True)
add("get", "/module-offerings/{offering_id}/analytics", "analytics_get_offering", "Read authorized offering analytics", STAFF + TEACHER, "DataObject", page=True)
add("get", "/me/targets", "analytics_list_my_targets", "List personal targets", ["student"], "Target", page=True)
add("post", "/me/targets", "analytics_create_target", "Create a personal target", ["student"], "Target", status=201, request="TargetWrite", idem=True)
add("patch", "/me/targets/{target_id}", "analytics_update_target", "Update a personal target", ["student"], "Target", request="TargetWrite", revision=True)
add("get", "/me/notifications", "notifications_list_mine", "List private inbox notifications", AUTH, "Notification", page=True)
add("post", "/notifications/{notification_id}/read", "notifications_mark_read", "Mark an owned notification read", AUTH, "Notification", idem=True, gates=["U07"])
add("post", "/me/notifications/read-all", "notifications_mark_all_read", "Mark all current-account notifications read", AUTH, "Receipt", idem=True, gates=["U07"])
add("post", "/me/devices", "notifications_register_device", "Register a device for optional push delivery", AUTH, "Receipt", request="DeviceWrite", idem=True)
add("delete", "/me/devices/{device_id}", "notifications_revoke_device", "Revoke an owned device registration", AUTH, "Receipt", status=204, idem=True)
add("get", "/audit-events", "operations_list_audit_events", "Read authorized audit events", STAFF, "DataObject", page=True, query=[("target_type", "string", False), ("target_id", "string", False)])
add("get", "/health/live", "operations_health_live", "Process liveness probe", [], "Receipt", public=True)
add("get", "/health/ready", "operations_health_ready", "Dependency readiness probe without sensitive details", [], "DataObject", public=True)

# Request schemas.
S.update({
    "LoginRequest": obj({"login_id": {"type": "string", "format": "email", "minLength": 3}, "password": {"type": "string", "minLength": 1, "writeOnly": True}, "client_kind": {"type": "string", "enum": ["native", "browser"]}, "role_context": {**ref("RoleCode"), "description": "Required only when the account has more than one active role. Permissions are never unioned."}}, ["login_id", "password", "client_kind"]),
    "PasswordChangeRequest": obj({"current_password": {"type": "string", "minLength": 1, "writeOnly": True}, "new_password": {"type": "string", "minLength": 1, "writeOnly": True}}, ["current_password", "new_password"]),
    "PasswordResetRequest": obj({"email": {"type": "string", "format": "email"}}, ["email"]),
    "PasswordResetConfirmRequest": obj({"token": {"type": "string", "minLength": 1}, "new_password": {"type": "string", "minLength": 1, "writeOnly": True}}, ["token", "new_password"]),
    "RefreshRequest": obj({"refresh_token": {"type": "string", "writeOnly": True}}),
    "PreferencesRequest": obj({"locale": {"type": "string", "enum": ["en", "my"]}, "timezone": {"type": "string"}}),
    "UserCreateRequest": obj({"email": {"type": "string", "format": "email", "minLength": 3, "maxLength": 254}, "login_id": {"type": "string", "format": "email", "minLength": 3, "maxLength": 254}, "password": {"type": "string", "minLength": 1, "writeOnly": True}, "display_name": {"type": "string", "minLength": 1, "maxLength": 200}, "role": ref("RoleCode")}, ["email", "login_id", "password", "display_name", "role"]),
    "UserPatchRequest": obj({"display_name": {"type": "string", "maxLength": 200}, "email": {"type": "string", "format": "email", "maxLength": 254}}),
    "ReasonRequest": obj({"reason": {"type": "string", "minLength": 1, "maxLength": 1000}}, ["reason"]),
    "AcademicYearWrite": obj({"label": {"type": "string", "maxLength": 32}, "start_date": ref("Date"), "end_date": ref("Date"), "state": {"type": "string"}}, ["label", "start_date", "end_date"]),
    "TermWrite": obj({"academic_year_id": ref("Id"), "term_number": {"type": "integer", "enum": [1, 2]}, "start_date": ref("Date"), "end_date": ref("Date"), "state": {"type": "string"}}, ["academic_year_id", "term_number", "start_date", "end_date"]),
    "ProgramWrite": obj({"code": {"type": "string"}, "name": {"type": "string"}, "is_active": {"type": "boolean"}}, ["code", "name"]),
    "ProgramSemesterWrite": obj({"program_id": ref("Id"), "semester_number": {"type": "integer", "minimum": 1}, "is_active": {"type": "boolean"}}, ["program_id", "semester_number"]),
    "ProgramSemesterBulkRequest": obj({"program_id": ref("Id"), "semester_numbers": {"type": "array", "minItems": 1, "maxItems": 20, "uniqueItems": True, "items": {"type": "integer", "minimum": 1, "maximum": 65535}}}, ["program_id", "semester_numbers"]),
    "TermProgramWrite": obj({"term_id": ref("Id"), "program_id": ref("Id")}, ["term_id", "program_id"]),
    "TermProgramSemesterWrite": obj({"term_program_id": ref("Id"), "program_semester_id": ref("Id")}, ["term_program_id", "program_semester_id"]),
    "TermCurriculumModuleWrite": obj({"term_program_semester_id": ref("Id"), "curriculum_module_id": ref("Id")}, ["term_program_semester_id", "curriculum_module_id"]),
    "TermCurriculumModuleBulkRequest": obj({"term_program_semester_id": ref("Id"), "curriculum_module_ids": {"type": "array", "minItems": 1, "maxItems": 100, "uniqueItems": True, "items": ref("Id")}}, ["term_program_semester_id", "curriculum_module_ids"]),
    "TermSetupStatusWrite": obj({"is_active": {"type": "boolean"}}, ["is_active"]),
    "ModuleWrite": obj({"code": {"type": "string"}, "name": {"type": "string"}, "semester_number": {"type": "integer", "minimum": 1}, "is_active": {"type": "boolean"}}, ["code", "name", "semester_number"]),
    "ModulePatchRequest": obj({"code": {"type": "string", "maxLength": 64}, "name": {"type": "string", "maxLength": 200}, "semester_number": {"type": "integer", "minimum": 1}, "is_active": {"type": "boolean"}}),
    "CurriculumModuleWrite": obj({"module_id": ref("Id"), "program_semester_id": ref("Id"), "is_active": {"type": "boolean"}}, ["module_id", "program_semester_id"]),
    "TermPlacementWrite": obj({"student_id": ref("Id"), "term_id": ref("Id"), "program_id": ref("Id"), "semester_number": {"type": "integer", "minimum": 1}, "roll_number": {"type": "string"}, "section_code": {"type": "string", "default": ""}}, ["student_id", "term_id", "program_id", "semester_number", "roll_number"]),
    "PlacementCorrectionRequest": obj({"program_id": ref("Id"), "semester_number": {"type": "integer", "minimum": 1}, "roll_number": {"type": "string"}, "section_code": {"type": "string"}, "reason": {"type": "string", "minLength": 1, "maxLength": 1000}}, ["reason"]),
    "AssignmentWrite": obj({"lecturer_id": ref("Id"), "responsibility_code": {"type": "string", "enum": ["responsible"]}}, ["lecturer_id", "responsibility_code"]),
    "ImportPreviewRequest": obj({"term_id": ref("Id"), "file": {"type": "string", "format": "binary"}}, ["term_id", "file"]),
    "ModuleImportPreviewRequest": obj({"file": {"type": "string", "format": "binary", "description": "One Modules sheet; max 10 MiB."}}, ["file"]),
    "ModuleImportConfirmRequest": obj({"preview_digest": {"type": "string", "pattern": "^[a-f0-9]{64}$"}}, ["preview_digest"]),
    "PeopleImportPreviewRequest": obj({"kind": {"type": "string", "enum": ["student_roll_call", "lecturer_timetable"]}, "term_id": {"type": "string", "description": "Required for student_roll_call and forbidden for lecturer_timetable."}, "files": {"type": "array", "minItems": 1, "maxItems": 20, "items": {"type": "string", "format": "binary", "description": "1–20 .xlsx student roll-call files, or exactly one .xls lecturer timetable file."}}}, ["kind", "files"]),
    "MarkImportPreviewRequest": obj({"offering_id": ref("Id"), "assessment_item_id": ref("Id"), "file": {"type": "string", "format": "binary"}}, ["offering_id", "assessment_item_id", "file"]),
    "ImportConfirmRequest": obj({"preview_digest": {"type": "string", "pattern": "^[a-f0-9]{64}$"}, "base_revision": {"type": "integer", "minimum": 1}}, ["preview_digest", "base_revision"]),
    "AssessmentCategoryWrite": obj({"code": {"type": "string", "maxLength": 64}, "name": {"type": "string", "maxLength": 120}}, ["code", "name"]),
    "AssessmentCategoryStatusWrite": obj({"is_active": {"type": "boolean"}}, ["is_active"]),
    "AssessmentPlanWrite": obj({"term_id": ref("Id"), "curriculum_module_id": ref("Id"), "total_mark": ref("AssessmentMark"), "scheduled_start_at": {"anyOf": [ref("DateTime"), {"type": "null"}]}, "scheduled_end_at": {"anyOf": [ref("DateTime"), {"type": "null"}]}}, ["term_id", "curriculum_module_id", "total_mark"]),
    "PlanCategoriesRequest": obj({"categories": {"type": "array", "minItems": 1, "items": obj({"assessment_category_id": ref("Id"), "allocated_marks": ref("AssessmentMark"), "position": {"type": "integer", "minimum": 1}}, ["assessment_category_id", "allocated_marks", "position"])}}, ["categories"]),
    "AssessmentItemWrite": obj({"plan_category_id": ref("Id"), "item_code": {"type": "string", "maxLength": 64}, "item_name": {"type": "string", "maxLength": 200}, "distributed_mark": ref("AssessmentMark"), "mode_code": {"type": "string", "enum": ["online", "in_person", "hybrid"]}, "opens_at": {"anyOf": [ref("DateTime"), {"type": "null"}]}, "closes_at": {"anyOf": [ref("DateTime"), {"type": "null"}]}}, ["plan_category_id", "item_code", "item_name", "distributed_mark", "mode_code"]),
    "AssessmentImportPreviewRequest": obj({"term_id": ref("Id"), "file": {"type": "string", "format": "binary", "description": "One .xlsx workbook, maximum 10 MiB, with AssessmentPlans, PlanCategories and AssessmentItems sheets."}}, ["term_id", "file"]),
    "AssessmentImportConfirmRequest": obj({"preview_digest": {"type": "string", "pattern": "^[a-f0-9]{64}$"}, "base_revision": {"type": "integer", "minimum": 1}}, ["preview_digest", "base_revision"]),
    "RevisionActionRequest": obj({"reason": {"type": ["string", "null"], "maxLength": 1000}}),
    "SubmissionWrite": obj({"text_payload": {"type": ["string", "null"]}, "url_payload": {"type": ["string", "null"], "format": "uri"}, "attachment_ids": {"type": "array", "items": ref("Id")}}, ["attachment_ids"]),
    "ExtensionWrite": obj({"student_id": ref("Id"), "revised_deadline": ref("DateTime"), "reason": {"type": "string", "minLength": 1, "maxLength": 1000}}, ["student_id", "revised_deadline", "reason"]),
    "AttachmentUploadRequest": obj({"file": {"type": "string", "format": "binary"}}, ["file"]),
    "BulkMarksRequest": obj({"marks": {"type": "array", "minItems": 1, "maxItems": 500, "items": obj({"student_id": ref("Id"), "total_mark": {"anyOf": [ref("AssessmentMark"), {"type": "null"}]}, "grading_state": {"type": "string", "enum": ["ungraded", "graded", "missing", "absent", "excused", "late"]}, "feedback": {"type": ["string", "null"]}}, ["student_id", "grading_state"])}}, ["marks"]),
    "PublicationPrepareRequest": obj({"term_id": ref("Id"), "scope_code": {"type": "string", "enum": ["term", "program_semester", "module_offering"]}, "scope_id": {"type": "string"}, "result_sheet_ids": {"type": "array", "minItems": 1, "items": ref("Id")}}, ["term_id", "scope_code", "result_sheet_ids"]),
    "TargetWrite": obj({"scope": {"type": "string"}, "target_value": ref("DecimalString")}, ["scope", "target_value"]),
    "DeviceWrite": obj({"provider_token": {"type": "string", "minLength": 1}, "platform_code": {"type": "string", "enum": ["android", "ios"]}}, ["provider_token", "platform_code"]),
})

spec = {
    "openapi": "3.1.2",
    "info": {"title": "Assess Matrix Clean-Room API", "version": "2.13.0", "description": "v2.13 adds read-only directories and published frozen student totals; the v2.12 institutional policy gates remain unchanged."},
    "servers": [{"url": "http://127.0.0.1:8000/api/v2", "description": "Local development"}, {"url": "https://api.assess-matrix.example/api/v2", "description": "Production placeholder; replace at deployment"}],
    "security": [{"bearerAuth": []}, {"sessionCookie": []}],
    "paths": paths,
    "components": {"securitySchemes": {"bearerAuth": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}, "sessionCookie": {"type": "apiKey", "in": "cookie", "name": "sessionid", "description": "Browser session. Unsafe cookie-authenticated requests require X-CSRFToken."}}, "schemas": S},
}


def ts_type(schema: dict[str, Any]) -> str:
    if "$ref" in schema:
        return schema["$ref"].split("/")[-1]
    if "anyOf" in schema:
        return " | ".join(ts_type(s) for s in schema["anyOf"])
    if "oneOf" in schema:
        return " | ".join(ts_type(s) for s in schema["oneOf"])
    if "allOf" in schema:
        return " & ".join(ts_type(s) for s in schema["allOf"])
    typ = schema.get("type")
    if isinstance(typ, list):
        return " | ".join({"string": "string", "integer": "number", "number": "number", "boolean": "boolean", "null": "null"}.get(t, "unknown") for t in typ)
    if "enum" in schema:
        return " | ".join(json.dumps(v) for v in schema["enum"])
    if typ == "array":
        item = ts_type(schema.get("items", {}))
        return f"Array<{item}>"
    if typ == "object":
        if "properties" not in schema:
            return "Record<string, unknown>" if schema.get("additionalProperties") else "Record<string, never>"
        required = set(schema.get("required", []))
        fields = [f"  {json.dumps(k)}{'?' if k not in required else ''}: {ts_type(v)};" for k, v in schema["properties"].items()]
        return "{\n" + "\n".join(fields) + "\n}"
    return {"string": "string", "integer": "number", "number": "number", "boolean": "boolean"}.get(typ, "unknown")


def write_types() -> None:
    lines = ["/* Generated from openapi.json by generate_contract.py. Do not edit by hand. */", "export interface components {", "  schemas: {"]
    for name, schema in S.items():
        lines.append(f"    {name}: {ts_type(schema)};")
    lines += ["  };", "}", "", "export interface paths {"]
    for path, methods in paths.items():
        lines.append(f"  {json.dumps(path)}: {{")
        for method, operation in methods.items():
            body_schema = operation.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema")
            if body_schema is None and operation.get("requestBody"):
                body_schema = next(iter(operation["requestBody"]["content"].values()))["schema"]
            req = ts_type(body_schema) if body_schema else "never"
            params_by_location: dict[str, list[dict[str, Any]]] = {"path": [], "query": [], "header": []}
            for parameter in operation.get("parameters", []):
                if parameter["in"] in params_by_location:
                    params_by_location[parameter["in"]].append(parameter)
            param_parts = []
            for location, parameters in params_by_location.items():
                if parameters:
                    fields = []
                    for parameter in parameters:
                        optional = "" if parameter.get("required") else "?"
                        fields.append(f"{json.dumps(parameter['name'])}{optional}: {ts_type(parameter['schema'])};")
                    param_parts.append(f"{location}: {{ {' '.join(fields)} }};")
            parameter_type = "{ " + " ".join(param_parts) + " }" if param_parts else "never"
            response_parts = []
            for code, response in operation["responses"].items():
                if "content" not in response:
                    response_type = "void"
                else:
                    media = next(iter(response["content"]))
                    response_type = ts_type(response["content"][media]["schema"])
                response_parts.append(f"{json.dumps(code)}: {response_type};")
            responses_type = "{ " + " ".join(response_parts) + " }"
            lines.append(f"    {method}: {{ operationId: {json.dumps(operation['operationId'])}; parameters: {parameter_type}; requestBody: {req}; responses: {responses_type}; }};")
        lines.append("  };")
    lines += ["}", ""]
    (ROOT / "api.d.ts").write_text("\n".join(lines))


def write_postman() -> None:
    items = []
    for op in ops:
        url_path = [part for part in op["path"].strip("/").split("/")]
        path = re.sub(r"\{([^}]+)\}", r":\1", op["path"])
        openapi_operation = paths[op["path"]][op["method"].lower()]
        header = [{"key": "Accept", "value": "application/json"}]
        query = []
        for parameter in openapi_operation.get("parameters", []):
            if parameter["in"] == "header":
                default = "{{revision}}" if parameter["name"] == "If-Match" else "{{idempotencyKey}}" if parameter["name"] == "Idempotency-Key" else "{{csrfToken}}"
                header.append({"key": parameter["name"], "value": default, "disabled": not parameter["required"]})
            elif parameter["in"] == "query":
                query.append({"key": parameter["name"], "value": "", "disabled": parameter.get("required") is False})
        raw_url = "{{baseUrl}}" + path
        if query:
            raw_url += "?" + "&".join(parameter["key"] + "={{" + parameter["key"] + "}}" for parameter in query)
        request: dict[str, Any] = {"method": op["method"], "header": header, "url": raw_url, "description": f"{op['summary']}\nAllowed roles: {', '.join(op['roles']) or 'public'}"}
        if op["operationId"] not in {"auth_login", "auth_refresh", "auth_logout", "auth_get_csrf_token", "operations_health_live", "operations_health_ready"}:
            request["auth"] = {"type": "bearer", "bearer": [{"key": "token", "value": "{{accessToken}}", "type": "string"}]}
        body = openapi_operation.get("requestBody", {}).get("content", {})
        if body:
            media = next(iter(body))
            example = body[media].get("example")
            if example is None and body[media].get("examples"):
                first_example = next(iter(body[media]["examples"].values()))
                if "$ref" in first_example:
                    example_name = first_example["$ref"].split("/")[-1]
                    example = spec["components"]["examples"][example_name]["value"]
                else:
                    example = first_example.get("value")
            if media == "multipart/form-data":
                fields = example or {"term_id": "2001"}
                formdata = []
                for k, v in fields.items():
                    if k == "file":
                        formdata.append({"key": k, "type": "file", "src": v})
                    elif k == "files":
                        formdata.extend({"key": k, "type": "file", "src": value} for value in (v if isinstance(v, list) else [v]))
                    else:
                        formdata.append({"key": k, "type": "text", "value": v if isinstance(v, str) else json.dumps(v)})
                request["body"] = {"mode": "formdata", "formdata": formdata}
            else:
                request["body"] = {"mode": "raw", "raw": json.dumps(example or {}, indent=2), "options": {"raw": {"language": "json"}}}
        items.append({"name": op["operationId"], "request": request})
    coll = {"info": {"name": "Assess Matrix API v2.13 (read-only workflow completion)", "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json", "description": "Generated from contracts/openapi.json. v2.13 adds own submission history, scoped extension and staff publication directories, and frozen result totals; policy gates remain unchanged."}, "variable": [{"key": "baseUrl", "value": "http://127.0.0.1:8000/api/v2"}, {"key": "accessToken", "value": ""}, {"key": "revision", "value": '\"1\"'}, {"key": "idempotencyKey", "value": "synthetic-key-change-me-001"}, {"key": "csrfToken", "value": ""}, {"key": "page", "value": "1"}, {"key": "page_size", "value": "20"}], "item": items}
    (ROOT / "assess-matrix-v2.postman_collection.json").write_text(json.dumps(coll, indent=2) + "\n")


def add_examples() -> None:
    examples = {
        "LoginNative": {"value": {"login_id": "synthetic.admin@example.invalid", "password": "Synthetic-Only-Password-123", "client_kind": "native", "role_context": "administrator"}},
        "ModuleCreate": {"value": {"code": "SYN-CS101", "name": "Synthetic Foundations", "semester_number": 1}},
        "ModulePatch": {"value": {"semester_number": 3}},
        "ProgramSemesterBulk": {"value": {"program_id": "3001", "semester_numbers": [1, 2, 3, 4, 5, 6, 7, 8]}},
        "ProgramSemesterBulkResponse": {"value": {"data": {"created": [{"id": "3101", "program_id": "3001", "semester_number": 1, "is_active": True, "revision": 1}], "skipped_existing": [2, 3]}}},
        "TermProgramCreate": {"value": {"term_id": "2001", "program_id": "3001"}},
        "TermProgramSemesterCreate": {"value": {"term_program_id": "3201", "program_semester_id": "3101"}},
        "TermCurriculumModuleCreate": {"value": {"term_program_semester_id": "3301", "curriculum_module_id": "4101"}},
        "TermCurriculumModuleBulk": {"value": {"term_program_semester_id": "3301", "curriculum_module_ids": ["4101", "4102"]}},
        "TermSetupStatus": {"value": {"is_active": False}},
        "TermCurriculumModuleBulkResponse": {"value": {"data": {"created": [{"id": "4201", "term_program_semester_id": "3301", "curriculum_module_id": "4101", "module_id": "4001", "module_code": "SYN-CS101", "module_name": "Synthetic Foundations", "is_active": True, "revision": 1}], "skipped_existing": ["4102"]}}},
        "ModuleResponse": {"value": {"data": {"id": "4001", "code": "SYN-CS101", "name": "Synthetic Foundations", "semester_number": 1, "is_active": True, "revision": 1}}},
        "PasswordChange": {"value": {"current_password": "Synthetic-Only-Password-123", "new_password": "Another-Synthetic-Only-Password-456"}},
        "AcademicImportPreview": {"value": {"term_id": "2001", "file": "./fixtures/term-setup-synthetic.xlsx"}},
        "ModuleCatalogImportPreview": {"value": {"file": "./fixtures/module-catalog-synthetic.xlsx"}},
        "ModuleCatalogImportConfirm": {"value": {"preview_digest": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}},
        "ModuleCatalogImportBatchResponse": {"value": {"data": {"id": "9101", "state": "previewed", "expires_at": "2026-12-25T18:00:00Z", "preview_digest": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "errors": [], "proposed_counts": {"modules_created": 1, "modules_updated": 1, "modules_unchanged": 0}, "rows": [{"row": 2, "code": "SYN-CS301", "name": "Synthetic Foundations", "semester_number": 3, "action": "update", "current_name": "Old Synthetic Name", "current_semester_number": 3}, {"row": 3, "code": "SYN-CS302", "name": "Synthetic Data", "semester_number": 3, "action": "create", "current_name": None, "current_semester_number": None}]}}},
        "ModuleCatalogImportReceiptResponse": {"value": {"data": {"id": "9101", "confirmed_at": "2026-12-25T17:05:00Z", "result_counts": {"modules_created": 2, "modules_updated": 1, "modules_unchanged": 39}}}},
        "PeopleImportPreview": {"value": {"kind": "student_roll_call", "term_id": "2001", "files": ["./fixtures/student-rollcall-synthetic.xlsx"]}},
        "PeopleImportConfirm": {"value": {"preview_digest": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"}},
        "PeopleImportBatchResponse": {"value": {"data": {"id": "9201", "kind": "student_roll_call", "term_id": "2001", "state": "previewed", "expires_at": "2026-12-25T20:00:00Z", "preview_digest": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc", "errors": [], "warnings": [], "proposed_counts": {"accounts_created": 1, "student_profiles_created": 1, "lecturer_profiles_created": 0, "student_roles_added": 1, "lecturer_roles_added": 0, "placements_created": 1, "placements_updated": 0, "placements_unchanged": 0, "source_rows_deduplicated": 0}, "rows": [{"source_file": "roster.xlsx", "sheet": "3CS (A)", "source_row": 8, "display_name": "Example Student", "email": "student1@gmail.com", "profile_action": "create", "placement_action": "create", "program_code": "CS", "semester_number": 3, "section_code": "A", "roll_number": "3CS1"}]}}},
        "PeopleImportReceiptResponse": {"value": {"data": {"id": "9201", "confirmed_at": "2026-12-25T17:10:00Z", "result_counts": {"accounts_created": 1, "student_profiles_created": 1, "lecturer_profiles_created": 0, "student_roles_added": 1, "lecturer_roles_added": 0, "placements_created": 1, "placements_updated": 0, "placements_unchanged": 0, "source_rows_deduplicated": 0}}}},
        "AssessmentImportPreview": {"value": {"term_id": "2001", "file": "./fixtures/assessment-setup-synthetic.xlsx"}},
        "AssessmentImportConfirm": {"value": {"preview_digest": "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd", "base_revision": 1}},
        "MarkImportPreview": {"value": {"offering_id": "8001", "assessment_item_id": "7001", "file": "./fixtures/markbook-synthetic.xlsx"}},
        "AttachmentUpload": {"value": {"file": "./fixtures/submission-synthetic.pdf"}},
        "TermPlacementCreate": {"value": {"student_id": "1001", "term_id": "2001", "program_id": "3001", "semester_number": 3, "roll_number": "SYN-001", "section_code": "A"}},
        "AssessmentPlanCreate": {"value": {"term_id": "2001", "curriculum_module_id": "4001", "total_mark": "40.00", "scheduled_start_at": "2027-01-10T09:00:00+06:30", "scheduled_end_at": "2027-04-20T17:00:00+06:30"}},
        "AssessmentItemCreate": {"value": {"plan_category_id": "7001", "item_code": "QUIZ-01", "item_name": "Synthetic quiz", "distributed_mark": "10.00", "mode_code": "online", "opens_at": "2027-02-01T09:00:00+06:30", "closes_at": "2027-02-05T17:00:00+06:30"}},
        "BulkMarks": {"value": {"marks": [{"student_id": "1001", "total_mark": "8.50", "grading_state": "graded", "feedback": "Synthetic feedback"}]}},
        "PublicationPrepare": {"value": {"term_id": "2001", "scope_code": "module_offering", "scope_id": "8001", "result_sheet_ids": ["9001"]}},
        "ValidationError": {"value": {"error": {"code": "validation_error", "detail": "One or more fields are invalid.", "fields": [{"field": "semester_number", "code": "unsupported_program_semester", "message": "This program and semester pair is not configured."}], "request_id": "req-synthetic-001"}}},
        "RevisionConflict": {"value": {"error": {"code": "revision_conflict", "detail": "The resource changed after it was read.", "fields": [], "request_id": "req-synthetic-002"}}},
        "TermPlacementResponse": {"value": {"data": {"id": "1101", "student_id": "1001", "term_id": "2001", "program_id": "3001", "semester_number": 3, "roll_number": "SYN-001", "section_code": "A", "state": "active", "revision": 1}}},
        "AssessmentPlanResponse": {"value": {"data": {"id": "6001", "term_id": "2001", "curriculum_module_id": "4001", "total_mark": "40.00", "scheduled_start_at": "2027-01-10T09:00:00+06:30", "scheduled_end_at": "2027-04-20T17:00:00+06:30", "state": "draft", "revision": 1, "categories": []}}},
        "AssessmentItemResponse": {"value": {"data": {"id": "7001", "assessment_plan_id": "6001", "plan_category_id": "7101", "module_offering_id": "8001", "item_code": "QUIZ-01", "item_name": "Synthetic quiz", "distributed_mark": "10.00", "mode_code": "online", "opens_at": "2027-02-01T09:00:00+06:30", "closes_at": "2027-02-05T17:00:00+06:30", "state": "draft", "revision": 1}}},
        "AssessmentImportBatchResponse": {"value": {"data": {"id": "9301", "term_id": "2001", "state": "previewed", "expires_at": "2026-12-27T18:00:00Z", "base_revision": 1, "preview_digest": "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd", "errors": [], "warnings": [], "proposed_counts": {"plans_created": 1, "plans_updated": 0, "plans_unchanged": 0, "plan_categories_written": 4, "items_created": 2, "items_updated": 0, "items_unchanged": 0}, "rows": [{"source_file": "assessment-setup.xlsx", "sheet": "AssessmentPlans", "row": 2, "record_type": "plan", "program_code": "CS", "semester_number": 3, "module_code": "SYN-CS301", "section_code": None, "category_code": None, "item_code": None, "item_name": None, "total_mark": "40.00", "allocated_marks": None, "distributed_mark": None, "mode_code": None, "scheduled_start_at": None, "scheduled_end_at": None, "opens_at": None, "closes_at": None, "position": None, "action": "create"}]}}},
        "AssessmentImportReceiptResponse": {"value": {"data": {"id": "9301", "confirmed_at": "2026-12-27T17:30:00Z", "result_counts": {"plans_created": 1, "plans_updated": 0, "plans_unchanged": 0, "plan_categories_written": 4, "items_created": 2, "items_updated": 0, "items_unchanged": 0}}}},
        "StudentAssessmentResponse": {"value": {"data": {"id": "1201", "student_id": "1001", "assessment_item_id": "7001", "total_mark": "8.50", "grading_state": "graded", "feedback": "Synthetic feedback", "released_at": None, "revision": 2}}},
        "BulkMarkResultResponse": {"value": {"data": {"written_count": 1, "revision": 2, "marks": [{"id": "1201", "student_id": "1001", "assessment_item_id": "7001", "total_mark": "8.50", "grading_state": "graded", "feedback": "Synthetic feedback", "released_at": None, "revision": 2}]}}},
        "LoginResponseExample": {"value": {"data": {"account": {"id": "1", "login_id": "synthetic.admin@example.invalid", "display_name": "Synthetic Administrator", "email": "synthetic.admin@example.invalid", "is_active": True, "active_roles": ["administrator"], "revision": 1}, "active_role": "administrator", "access_token": "synthetic.access.token", "refresh_token": "synthetic.refresh.token", "expires_in": 300, "password_change_required": False}}},
    }
    spec["components"]["examples"] = examples
    spec["paths"]["/auth/login"]["post"]["description"] += " Native login returns bearer tokens. Browser login sets HttpOnly, Secure, SameSite cookies and returns null token fields. If an account has more than one active role, role_context must name exactly one; permission sets are never unioned."
    spec["paths"]["/auth/refresh"]["post"]["description"] += " Native clients send refresh_token. Browser clients send an empty JSON object with session cookie and CSRF header; refreshed credentials remain in cookies."
    spec["paths"]["/auth/csrf-token"]["get"]["responses"]["200"]["headers"] = {"Set-Cookie": {"description": "Sets the browser CSRF cookie; use its value in X-CSRFToken on unsafe cookie-authenticated requests.", "schema": {"type": "string"}}}
    for auth_path in ("/auth/login", "/auth/refresh"):
        spec["paths"][auth_path]["post"]["responses"]["200"]["headers"] = {"Set-Cookie": {"description": "Browser transport only: sets or rotates secure session and CSRF cookies. Native transport returns bearer tokens in the response body.", "schema": {"type": "string"}}}
    spec["paths"]["/auth/logout"]["post"]["responses"]["204"]["headers"] = {"Set-Cookie": {"description": "Clears browser session cookies when cookie-authenticated.", "schema": {"type": "string"}}}
    examples_by_operation = {
        "academics_bulk_create_program_semesters": ("application/json", "ProgramSemesterBulk"),
        "academics_create_term_program": ("application/json", "TermProgramCreate"),
        "academics_create_term_program_semester": ("application/json", "TermProgramSemesterCreate"),
        "academics_create_term_curriculum_module": ("application/json", "TermCurriculumModuleCreate"),
        "academics_bulk_create_term_curriculum_modules": ("application/json", "TermCurriculumModuleBulk"),
        "academics_update_term_program": ("application/json", "TermSetupStatus"),
        "academics_update_term_program_semester": ("application/json", "TermSetupStatus"),
        "academics_update_term_curriculum_module": ("application/json", "TermSetupStatus"),
        "academics_create_module": ("application/json", "ModuleCreate"),
        "academics_update_module": ("application/json", "ModulePatch"),
        "auth_login": ("application/json", "LoginNative"),
        "auth_change_password": ("application/json", "PasswordChange"),
        "imports_preview_academic_workbook": ("multipart/form-data", "AcademicImportPreview"),
        "imports_preview_module_catalog": ("multipart/form-data", "ModuleCatalogImportPreview"),
        "imports_confirm_module_catalog": ("application/json", "ModuleCatalogImportConfirm"),
        "imports_preview_people_workbook": ("multipart/form-data", "PeopleImportPreview"),
        "imports_confirm_people_workbook": ("application/json", "PeopleImportConfirm"),
        "assessments_preview_import": ("multipart/form-data", "AssessmentImportPreview"),
        "assessments_confirm_import": ("application/json", "AssessmentImportConfirm"),
        "marking_preview_import": ("multipart/form-data", "MarkImportPreview"),
        "submissions_create_attachment": ("multipart/form-data", "AttachmentUpload"),
        "academics_create_term_placement": ("application/json", "TermPlacementCreate"),
        "assessments_create_plan": ("application/json", "AssessmentPlanCreate"),
        "assessments_create_item": ("application/json", "AssessmentItemCreate"),
        "marking_write_marks": ("application/json", "BulkMarks"),
        "results_prepare_publication": ("application/json", "PublicationPrepare"),
    }
    for path, methods in paths.items():
        for method, operation in methods.items():
            selected = examples_by_operation.get(operation["operationId"])
            if selected:
                media, example_name = selected
                operation["requestBody"]["content"][media]["examples"] = {example_name: {"$ref": f"#/components/examples/{example_name}"}}
            if "400" in operation["responses"]:
                operation["responses"]["400"]["content"]["application/json"]["examples"] = {"ValidationError": {"$ref": "#/components/examples/ValidationError"}}
            if "409" in operation["responses"]:
                operation["responses"]["409"]["content"]["application/json"]["examples"] = {"RevisionConflict": {"$ref": "#/components/examples/RevisionConflict"}}
    response_examples = {
        "academics_bulk_create_program_semesters": "ProgramSemesterBulkResponse",
        "academics_bulk_create_term_curriculum_modules": "TermCurriculumModuleBulkResponse",
        "academics_create_module": "ModuleResponse",
        "academics_update_module": "ModuleResponse",
        "auth_login": "LoginResponseExample",
        "academics_create_term_placement": "TermPlacementResponse",
        "assessments_create_plan": "AssessmentPlanResponse",
        "assessments_create_item": "AssessmentItemResponse",
        "assessments_preview_import": "AssessmentImportBatchResponse",
        "assessments_confirm_import": "AssessmentImportReceiptResponse",
        "marking_write_marks": "BulkMarkResultResponse",
        "imports_preview_module_catalog": "ModuleCatalogImportBatchResponse",
        "imports_confirm_module_catalog": "ModuleCatalogImportReceiptResponse",
        "imports_preview_people_workbook": "PeopleImportBatchResponse",
        "imports_confirm_people_workbook": "PeopleImportReceiptResponse",
    }
    for methods in paths.values():
        for operation in methods.values():
            example_name = response_examples.get(operation["operationId"])
            if example_name:
                success_code = "200" if "200" in operation["responses"] else "201"
                success = operation["responses"][success_code]
                success["content"]["application/json"]["examples"] = {example_name: {"$ref": f"#/components/examples/{example_name}"}}


def main() -> None:
    add_examples()
    (ROOT / "openapi.json").write_text(json.dumps(spec, indent=2) + "\n")
    write_types()
    write_postman()
    (ROOT / "operation-inventory.json").write_text(json.dumps(ops, indent=2) + "\n")
    cases = []
    for op in ops:
        operation = paths[op["path"]][op["method"].lower()]
        success = next((int(k) for k in operation["responses"] if k in {"200", "201", "202", "204"}), 200)
        names = ["success_contract", "response_schema"]
        if op["roles"]: names += ["unauthenticated_401", "forbidden_role_403"]
        if operation.get("x-object-scope") or any(token in op["path"] for token in ("/me/", "/submissions/", "/attachments/", "/notifications/")):
            names += ["out_of_scope_object_404"]
        parameter_names = {parameter["name"] for parameter in operation.get("parameters", [])}
        if "If-Match" in parameter_names: names += ["stale_revision_409"]
        elif any(action in op["path"] for action in ("/activate", "/publish", "/lock", "/verify", "/submit", "/confirm", "/return", "/release", "/cancel", "/end")):
            names += ["invalid_lifecycle_state_409"]
        if "Idempotency-Key" in parameter_names: names += ["idempotent_retry_behavior"]
        if "requestBody" in operation: names += ["invalid_request_400"]
        cases.append({"operation_id": op["operationId"], "method": op["method"], "path": op["path"], "success_status": success, "allowed_roles": op["roles"], "open_policy_gates": operation.get("x-open-decision-gates", []), "required_scenarios": names})
    (ROOT / "contract-cases.json").write_text(json.dumps(cases, indent=2) + "\n")
    print(f"Generated {len(ops)} operations and {len(S)} schemas")


if __name__ == "__main__":
    main()
