"""Check OpenAPI structure, JSON Schema examples and generated artifact parity."""

from __future__ import annotations

import json
import re
from pathlib import Path

from jsonschema import Draft202012Validator, RefResolver

ROOT = Path(__file__).resolve().parent
spec = json.loads((ROOT / "openapi.json").read_text())
errors: list[str] = []


def resolve_ref(reference: str):
    if not reference.startswith("#/"):
        errors.append(f"External reference is not allowed in the clean-room contract: {reference}")
        return None
    current = spec
    try:
        for segment in reference[2:].split("/"):
            current = current[segment]
        return current
    except (KeyError, TypeError):
        errors.append(f"Dangling reference: {reference}")
        return None


def walk(value, location="contract"):
    if isinstance(value, dict):
        if "$ref" in value:
            resolve_ref(value["$ref"])
        for key, item in value.items():
            walk(item, f"{location}/{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            walk(item, f"{location}/{index}")


assert spec.get("openapi") == "3.1.2", "Contract must remain on OpenAPI 3.1.2."
assert spec.get("info", {}).get("version") == "2.12.0", "Unexpected API contract amendment version."
walk(spec)

operation_ids = []
for path, path_item in spec["paths"].items():
    expected_path_params = set(re.findall(r"\{([^}]+)\}", path))
    for method, operation in path_item.items():
        if method.lower() not in {"get", "post", "put", "patch", "delete"}:
            continue
        operation_ids.append(operation.get("operationId"))
        if not operation.get("operationId"):
            errors.append(f"Missing operationId: {method} {path}")
        if not operation.get("x-allowed-roles") and operation.get("security") != []:
            errors.append(f"Missing role metadata: {method} {path}")
        params = [p for p in operation.get("parameters", []) if p["in"] == "path"]
        actual_path_params = {p["name"] for p in params}
        if actual_path_params != expected_path_params:
            errors.append(f"Path parameter mismatch for {method} {path}: {expected_path_params} != {actual_path_params}")
        if not {"400", "401", "403", "404", "409", "429"}.issubset(operation.get("responses", {})):
            errors.append(f"Missing common error response: {method} {path}")

if len(operation_ids) != len(set(operation_ids)):
    errors.append("Operation IDs are not unique.")

for name, schema in spec["components"]["schemas"].items():
    try:
        Draft202012Validator.check_schema(schema)
    except Exception as exc:
        errors.append(f"Invalid component schema {name}: {exc}")

resolver = RefResolver.from_schema(spec)
example_schemas = {
    "ProgramSemesterBulk": "ProgramSemesterBulkRequest",
    "ProgramSemesterBulkResponse": "DataProgramSemesterBulkResult",
    "TermProgramCreate": "TermProgramWrite",
    "TermProgramSemesterCreate": "TermProgramSemesterWrite",
    "TermCurriculumModuleCreate": "TermCurriculumModuleWrite",
    "TermCurriculumModuleBulk": "TermCurriculumModuleBulkRequest",
    "TermSetupStatus": "TermSetupStatusWrite",
    "TermCurriculumModuleBulkResponse": "DataTermCurriculumModuleBulkResult",
    "ModuleCreate": "ModuleWrite",
    "ModulePatch": "ModulePatchRequest",
    "ModuleResponse": "DataModule",
    "LoginNative": "LoginRequest",
    "AcademicImportPreview": "ImportPreviewRequest",
    "ModuleCatalogImportPreview": "ModuleImportPreviewRequest",
    "ModuleCatalogImportConfirm": "ModuleImportConfirmRequest",
    "ModuleCatalogImportBatchResponse": "DataModuleImportBatch",
    "ModuleCatalogImportReceiptResponse": "DataModuleImportReceipt",
    "PeopleImportPreview": "PeopleImportPreviewRequest",
    "PeopleImportConfirm": "ModuleImportConfirmRequest",
    "PeopleImportBatchResponse": "DataPeopleImportBatch",
    "PeopleImportReceiptResponse": "DataPeopleImportReceipt",
    "AssessmentImportPreview": "AssessmentImportPreviewRequest",
    "AssessmentImportConfirm": "AssessmentImportConfirmRequest",
    "AssessmentImportBatchResponse": "DataAssessmentImportBatch",
    "AssessmentImportReceiptResponse": "DataAssessmentImportReceipt",
    "MarkImportPreview": "MarkImportPreviewRequest",
    "AttachmentUpload": "AttachmentUploadRequest",
    "TermPlacementCreate": "TermPlacementWrite",
    "AssessmentPlanCreate": "AssessmentPlanWrite",
    "AssessmentItemCreate": "AssessmentItemWrite",
    "BulkMarks": "BulkMarksRequest",
    "PublicationPrepare": "PublicationPrepareRequest",
    "ValidationError": "ErrorEnvelope",
    "RevisionConflict": "ErrorEnvelope",
    "TermPlacementResponse": "DataTermPlacement",
    "AssessmentPlanResponse": "DataAssessmentPlan",
    "AssessmentItemResponse": "DataAssessmentItem",
    "StudentAssessmentResponse": "DataStudentAssessment",
    "BulkMarkResultResponse": "DataBulkMarkResult",
    "LoginResponseExample": "LoginResponse",
}
for example_name, example in spec["components"].get("examples", {}).items():
    value = example.get("value")
    if value is None:
        errors.append(f"Example {example_name} has no value.")
        continue
    schema_name = example_schemas.get(example_name)
    if schema_name:
        try:
            Draft202012Validator(resolve_ref(f"#/components/schemas/{schema_name}"), resolver=resolver).validate(value)
        except Exception as exc:
            errors.append(f"Example {example_name} does not validate against {schema_name}: {exc}")

inventory = json.loads((ROOT / "operation-inventory.json").read_text())
cases = json.loads((ROOT / "contract-cases.json").read_text())
postman = json.loads((ROOT / "assess-matrix-v2.postman_collection.json").read_text())
if {item["operationId"] for item in inventory} != set(operation_ids):
    errors.append("Generated operation inventory differs from OpenAPI.")
if {item["operation_id"] for item in cases} != set(operation_ids):
    errors.append("Contract case matrix differs from OpenAPI.")
if {item["name"] for item in postman["item"]} != set(operation_ids):
    errors.append("Postman request names differ from OpenAPI operation IDs.")

for forbidden in ("/gpa", "progression", "exam-marks", "final-exam", "/ai/"):
    if any(forbidden in path.lower() for path in spec["paths"]):
        errors.append(f"Forbidden or deferred route appears in contract: {forbidden}")

types_text = (ROOT / "api.d.ts").read_text()
if "export interface components" not in types_text or "export interface paths" not in types_text:
    errors.append("Generated TypeScript declarations are incomplete.")
for operation_id in operation_ids:
    if operation_id not in types_text:
        errors.append(f"Generated TypeScript declarations omit operation {operation_id}.")

if errors:
    raise SystemExit("\n".join(errors))
print(f"Validated OpenAPI {spec['openapi']}: {len(operation_ids)} operations, {len(spec['components']['schemas'])} schemas, {len(cases)} contract cases, {len(postman['item'])} Postman requests.")
