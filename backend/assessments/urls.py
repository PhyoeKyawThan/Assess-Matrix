from django.urls import path

from .views import (
    CategoryDetail,
    CategoryList,
    ItemAction,
    ItemDetail,
    ItemList,
    PlanAction,
    PlanDetail,
    PlanList,
)

urlpatterns = [
    path("assessment-plans/", PlanList.as_view()),
    path("assessment-plans/<uuid:id>/", PlanDetail.as_view()),
    path("assessment-plans/<uuid:id>/publish/", PlanAction.as_view()),
    path("assessment-plans/<uuid:id>/revise/", PlanAction.as_view(action="revise")),
    path("assessment-categories/", CategoryList.as_view()),
    path("assessment-categories/<uuid:id>/", CategoryDetail.as_view()),
    path("assessment-items/", ItemList.as_view()),
    path("assessment-items/<uuid:id>/", ItemDetail.as_view()),
    path("assessment-items/<uuid:id>/publish/", ItemAction.as_view()),
    path("assessment-items/<uuid:id>/close/", ItemAction.as_view(action="close")),
]
