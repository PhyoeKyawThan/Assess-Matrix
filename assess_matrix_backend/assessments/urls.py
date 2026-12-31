from django.urls import path

from assessments.api import (
    activate_assessment_plan,
    assessment_categories,
    assessment_category_detail,
    assessment_item_detail,
    assessment_plan_categories,
    assessment_plan_detail,
    assessment_plans,
    cancel_assessment_item,
    offering_assessment_items,
    publish_assessment_item,
)
from assessments.import_api import (
    assessment_import_template,
    confirm_assessment_import,
    preview_assessment_import,
)

urlpatterns = [
    path("assessment-categories", assessment_categories, name="assessment-categories"),
    path("assessment-categories/<category_id>", assessment_category_detail, name="assessment-category-detail"),
    path("assessment-plans", assessment_plans, name="assessment-plans"),
    path("assessment-plans/<plan_id>", assessment_plan_detail, name="assessment-plan-detail"),
    path("assessment-plans/<plan_id>/categories", assessment_plan_categories, name="assessment-plan-categories"),
    path("assessment-plans/<plan_id>/activate", activate_assessment_plan, name="assessment-plan-activate"),
    path("module-offerings/<offering_id>/assessment-items", offering_assessment_items, name="offering-assessment-items"),
    path("assessment-items/<item_id>", assessment_item_detail, name="assessment-item-detail"),
    path("assessment-items/<item_id>/publish", publish_assessment_item, name="assessment-item-publish"),
    path("assessment-items/<item_id>/cancel", cancel_assessment_item, name="assessment-item-cancel"),
    path("terms/<term_id>/assessment-import-template", assessment_import_template, name="assessment-import-template"),
    path("assessment-import-previews", preview_assessment_import, name="assessment-import-preview"),
    path("assessment-import-previews/<batch_id>/confirm", confirm_assessment_import, name="assessment-import-confirm"),
]
