from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless

from django.db import close_old_connections, connection
from django.test import TransactionTestCase, override_settings
from rest_framework.test import APIClient

from academics.models import (
    AcademicYear,
    CurriculumModule,
    Module,
    ModuleEnrollment,
    ModuleOffering,
    Program,
    ProgramSemester,
    Term,
    TermCurriculumModule,
    TermProgram,
    TermProgramSemester,
)
from accounts.models import RoleAssignment, StudentProfile, UserAccount


@skipUnless(connection.vendor == "mysql", "This concurrency check requires the configured MySQL backend.")
@override_settings(ALLOWED_HOSTS=["testserver", "localhost"])
class MySQLRosterConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def test_simultaneous_placements_share_one_offering_and_keep_both_enrollments(self):
        admin = UserAccount.objects.create_user("mysql.phase6.admin@example.invalid", "Synthetic-Password-482!", display_name="Synthetic Admin")
        RoleAssignment.objects.create(user=admin, role="administrator")
        year = AcademicYear.objects.create(label="2026-2027", start_date="2026-09-01", end_date="2027-08-31")
        term = Term.objects.create(academic_year=year, term_number=1, start_date="2026-09-01", end_date="2027-01-31")
        program = Program.objects.create(code="CS", name="Computer Science")
        semester = ProgramSemester.objects.create(program=program, semester_number=1)
        module = Module.objects.create(code="CS101", name="Foundations", semester_number=1)
        mapping = CurriculumModule.objects.create(module=module, program_semester=semester)
        term_program = TermProgram.objects.create(term=term, program=program)
        term_semester = TermProgramSemester.objects.create(term_program=term_program, program_semester=semester)
        TermCurriculumModule.objects.create(term_program_semester=term_semester, curriculum_module=mapping)
        students = []
        for number in range(2):
            user = UserAccount.objects.create_user(f"mysql.phase6.student{number}@example.invalid", "Synthetic-Password-482!", display_name=f"Student {number}")
            students.append(StudentProfile.objects.create(user=user, ))

        clients = []
        for _key in ("mysql-phase6-actor-a", "mysql-phase6-actor-b"):
            client = APIClient()
            login = client.post("/api/v2/auth/login", {"login_id": admin.login_id, "password": "Synthetic-Password-482!", "client_kind": "native"}, format="json")
            self.assertEqual(login.status_code, 200, login.content)
            client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.json()['data']['access_token']}")
            clients.append(client)

        barrier = Barrier(2)

        def place(index):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                response = clients[index].post("/api/v2/term-placements", {"student_id": str(students[index].pk), "term_id": str(term.pk), "program_id": str(program.pk), "semester_number": 1, "roll_number": f"C-{index}", "section_code": "A"}, format="json", HTTP_IDEMPOTENCY_KEY=f"mysql-phase6-place-{index}")
                return response.status_code, response.content
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(place, range(2)))
        self.assertEqual([status for status, _ in outcomes], [201, 201], outcomes)
        self.assertEqual(ModuleOffering.objects.filter(term=term, curriculum_module=mapping, section_code="A").count(), 1)
        self.assertEqual(ModuleEnrollment.objects.filter(module_offering__term=term, membership_state="active").count(), 2)
