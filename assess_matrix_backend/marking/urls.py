from django.urls import path

from marking import api, imports

urlpatterns = [
    path("assessment-items/<item_id>/markbook", api.markbook),
    path("assessment-items/<item_id>/marks", api.update_marks),
    path("assessment-items/<item_id>/marks/release", api.release),
    path("me/marks", api.my_marks),
    path("module-offerings/<offering_id>/markbook-template", imports.template),
    path("mark-import-previews", imports.preview),
    path("mark-import-previews/<batch_id>/confirm", imports.confirm),
]
