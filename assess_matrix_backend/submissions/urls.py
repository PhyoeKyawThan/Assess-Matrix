from django.urls import path

from submissions.api import (
    attachment_download,
    attachment_upload,
    create_extension,
    item_submissions,
    my_submissions,
    my_tasks,
    submission_versions,
    update_extension,
)

urlpatterns = [
    path("submission-versions/<version_id>/attachments", attachment_upload),
    path("attachments/<attachment_id>/download", attachment_download),
    path("me/tasks", my_tasks, name="my-tasks"),
    path("me/submissions", my_submissions, name="my-submissions"),
    path("assessment-items/<item_id>/submissions", item_submissions, name="item-submissions"),
    path("submissions/<submission_id>/versions", submission_versions, name="submission-versions"),
    path("assessment-items/<item_id>/extensions", create_extension, name="assessment-item-extension-create"),
    path("assessment-extensions/<extension_id>", update_extension, name="assessment-extension-update"),
]
