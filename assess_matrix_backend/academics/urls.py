from django.urls import path

from academics.api import bulk_program_semesters, catalog_collection, catalog_detail
from academics.enrollment_api import (
    assignments,
    directory,
    end_assignment,
    module_offerings,
    offering_roster,
    placement_correction,
    term_placement_detail,
    term_placements,
)
from academics.import_api import (
    confirm_academic_import,
    get_academic_import,
    list_term_import_history,
    preview_academic_import,
)
from academics.import_template import academic_template
from academics.module_import_api import confirm_module_import, get_module_import, module_import_collection
from academics.people_import_api import confirm_people_import, get_people_import, people_import_collection
from academics.term_setup_api import (
    term_curriculum_modules,
    term_curriculum_modules_bulk,
    term_program_semesters,
    term_programs,
    term_setup_detail,
)

urlpatterns = [path("program-semesters/bulk", bulk_program_semesters, name="program-semesters-bulk")]
for route in ("academic-years", "terms", "programs", "program-semesters", "modules", "curriculum-modules"):
    urlpatterns.append(path(route, catalog_collection, {"kind": route}, name=f"{route}-list-create"))
    if route != "program-semesters":
        id_name = "term_id" if route == "terms" else "resource_id"
        kwargs = {"kind": route}
        urlpatterns.append(path(f"{route}/<{id_name}>", catalog_detail, kwargs, name=f"{route}-detail"))
    else:
        urlpatterns.append(path("program-semesters/<resource_id>", catalog_detail, {"kind": route}, name="program-semesters-detail"))

urlpatterns += [
    path("students", directory, {"kind": "student"}, name="students"),
    path("lecturers", directory, {"kind": "lecturer"}, name="lecturers"),
    path("me/offerings", module_offerings, name="my-offerings"),
    path("term-curriculum-modules/bulk", term_curriculum_modules_bulk, name="term-curriculum-modules-bulk"),
    path("term-programs", term_programs, name="term-programs-list-create"),
    path("term-programs/<resource_id>", term_setup_detail, {"kind": "term-programs"}, name="term-programs-detail"),
    path("term-program-semesters", term_program_semesters, name="term-program-semesters-list-create"),
    path("term-program-semesters/<resource_id>", term_setup_detail, {"kind": "term-program-semesters"}, name="term-program-semesters-detail"),
    path("term-curriculum-modules", term_curriculum_modules, name="term-curriculum-modules-list-create"),
    path("term-curriculum-modules/<resource_id>", term_setup_detail, {"kind": "term-curriculum-modules"}, name="term-curriculum-modules-detail"),
    path("module-import-previews", module_import_collection, name="module-import-preview-collection"),
    path("module-import-previews/<batch_id>", get_module_import, name="module-import-preview-detail"),
    path("module-import-previews/<batch_id>/confirm", confirm_module_import, name="module-import-preview-confirm"),
    path("people-import-previews", people_import_collection, name="people-import-preview-collection"),
    path("people-import-previews/<batch_id>", get_people_import, name="people-import-preview-detail"),
    path("people-import-previews/<batch_id>/confirm", confirm_people_import, name="people-import-preview-confirm"),
    path("academic-imports/template", academic_template, name="academic-import-template"),
    path("academic-imports/previews", preview_academic_import, name="academic-import-preview"),
    path("academic-imports/<batch_id>", get_academic_import, name="academic-import-detail"),
    path("academic-imports/<batch_id>/confirm", confirm_academic_import, name="academic-import-confirm"),
    path("terms/<term_id>/import-history", list_term_import_history, name="term-import-history"),
    path("term-placements", term_placements, name="term-placements"),
    path("term-placements/<placement_id>", term_placement_detail, name="term-placement-detail"),
    path("term-placements/<placement_id>/corrections", placement_correction, name="term-placement-corrections"),
    path("module-offerings", module_offerings, name="module-offerings"),
    path("module-offerings/<offering_id>/roster", offering_roster, name="module-offering-roster"),
    path("module-offerings/<offering_id>/assignments", assignments, name="module-offering-assignments"),
    path("teaching-assignments/<assignment_id>/end", end_assignment, name="teaching-assignment-end"),
]
