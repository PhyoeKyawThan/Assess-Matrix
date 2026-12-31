from django.urls import path

from results import api, reports

urlpatterns = [
    path("module-offerings/<offering_id>/result-sheets", api.sheets),
    path("publications", api.publications),
    path("publications/previews", api.prepare),
    path("publications/<publication_id>", api.detail),
    path("publications/<publication_id>/publish", api.publish),
    path("publications/<publication_id>/exports", reports.export),
    path("me/results", api.my_results),
    *[path(f"result-sheets/<sheet_id>/{action}", api.transition, {"action": action}) for action in api.TRANSITIONS],
]
