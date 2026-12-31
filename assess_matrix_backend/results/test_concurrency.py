from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless
from uuid import uuid4

from django.db import close_old_connections, connection
from django.test import TransactionTestCase
from rest_framework.test import APIClient

from academics.models import TeachingAssignment
from accounts.models import LecturerProfile
from marking.models import MarkRevision, StudentMark
from results.models import PublicationEntry
from results.tests import Review


@skipUnless(connection.vendor == "mysql", "Requires isolated MySQL row locks")
class ConcurrencyTests(Review, TransactionTestCase):
    def race(self, actors, method, urls, body):
        clients = []
        for user, role in actors:
            self.client = APIClient()
            self.login(user, role)
            clients.append(self.client)
        barrier = Barrier(2)

        def send(index):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                response = getattr(clients[index], method)(
                    "/api/v2" + urls[index], body, format="json",
                    HTTP_IDEMPOTENCY_KEY=uuid4().hex, HTTP_IF_MATCH='"1"',
                )
                return response.status_code
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(send, [0, 1])), [200, 409])

    def test_two_teachers_only_one_revision_wins(self):
        TeachingAssignment.objects.create(module_offering=self.offering,
            lecturer=LecturerProfile.objects.create(user=self.other_lecturer))
        self.race([(self.lecturer, "lecturer"), (self.other_lecturer, "lecturer")], "put",
                  [f"/assessment-items/{self.first_task.pk}/marks"] * 2,
                  {"marks": [{"student_id": self.student_id, "grading_state": "graded", "total_mark": "9"}]})
        self.assertEqual(StudentMark.objects.count(), 1)
        self.assertEqual(MarkRevision.objects.count(), 1)

    def test_overlapping_publications_only_one_wins(self):
        self.grade_both()
        self.lock()
        previews = [self.call("post", self.preview, self.scope, 201) for _ in range(2)]
        urls = [f"/publications/{p['id']}/publish" for p in previews]
        self.race([(self.admin, "administrator"), (self.affairs, "student_affairs")], "post", urls, {})
        self.assertEqual(PublicationEntry.objects.count(), 1)
