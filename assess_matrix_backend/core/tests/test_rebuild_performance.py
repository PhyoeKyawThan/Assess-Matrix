"""Opt in on disposable Django test databases with AM_RUN_BENCHMARKS=1."""
import os
from time import perf_counter
from unittest import skipUnless

from django.db import connection, transaction
from django.test import TestCase

from core.tests import test_rebuild_workflow


@skipUnless(os.getenv("AM_RUN_BENCHMARKS") == "1", "Explicit synthetic performance rehearsal")
class ImportBenchmark(TestCase):
    def test_import_and_page_counts(self):
        for size in (50, 200, 500):
            with transaction.atomic():
                flow = test_rebuild_workflow.RebuildLifecycle("test_two_term_lifecycle")
                flow.setUp()
                statements = 0

                def count(execute, sql, params, many, context):
                    nonlocal statements
                    statements += 1
                    return execute(sql, params, many, context)

                with connection.execute_wrapper(count):
                    start = perf_counter()
                    flow.import_class(size)
                    elapsed = perf_counter() - start
                    queries = statements
                    statements = 0
                    start = perf_counter()
                    page = flow.call("get", "/students", query="?page_size=100")
                    self.assertEqual(page["page"]["total"], size)
                    self.assertLessEqual(statements, 12)
                    print(f"{connection.vendor} students={size} workbook_s={elapsed:.3f} sql={queries} "
                          f"directory_ms={(perf_counter()-start)*1000:.1f} page_sql={statements}")
                transaction.set_rollback(True)
