"""Offline inventory consistency check; not an OpenAPI standards validator."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
spec = json.loads((root / "postman/specs/assess-matrix-v1.json").read_text())
collection = json.loads((root / "postman/collections/assess-matrix-v1.postman_collection.json").read_text())
operations = {}
for path, methods in spec["paths"].items():
    for method, operation in methods.items():
        key = operation["operationId"]
        assert key not in operations, key
        operations[key] = (method.upper(), "{{base_url}}" + path.replace("{id}", "{{resource_id}}"))
        assert operation["x-contract-status"] in {
            "draft-specific", "approved-s02", "approved-s03", "approved-s04", "approved-s05",
            "approved-s06", "approved-s07", "approved-s08", "approved-s09", "approved-s10", "approved-s11",
        }, key

def requests(items):
    for item in items:
        if "item" in item:
            yield from requests(item["item"])
        else:
            yield item

actual = {}
for item in requests(collection["item"]):
    assert item["name"] not in actual, item["name"]
    actual[item["name"]] = (item["request"]["method"], item["request"]["url"])
assert operations == actual, "Collection and OpenAPI operation inventory differ"

def check_refs(value):
    if isinstance(value, dict):
        if "$ref" in value:
            ref = value["$ref"]
            assert ref.startswith("#/"), ref
            target = spec
            for part in ref[2:].split("/"):
                target = target[part.replace("~1", "/").replace("~0", "~")]
        for child in value.values():
            check_refs(child)
    elif isinstance(value, list):
        for child in value:
            check_refs(child)

check_refs(spec)
print(f"{len(operations)} operations match; internal references resolve.")
