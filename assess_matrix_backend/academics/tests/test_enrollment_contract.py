from django.test import TestCase, override_settings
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
    TermPlacement,
    TermProgram,
    TermProgramSemester,
)
from accounts.models import LecturerProfile, RoleAssignment, StudentProfile, UserAccount
from accounts.tests.test_account_contract import assert_contract


@override_settings(ALLOWED_HOSTS=["testserver", "localhost"])
class EnrollmentContractTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = self.user("phase6.admin@example.invalid", "administrator")
        self.student = self.user("phase6.student@example.invalid", "student")
        self.profile = StudentProfile.objects.create(user=self.student, )
        self.lecturer = self.user("phase6.lecturer@example.invalid", "lecturer")
        self.lecturer_profile = LecturerProfile.objects.create(user=self.lecturer, )
        year = AcademicYear.objects.create(label="2026-2027", start_date="2026-09-01", end_date="2027-08-31")
        self.term = Term.objects.create(academic_year=year, term_number=1, start_date="2026-09-01", end_date="2027-01-31")
        self.program = Program.objects.create(code="CS", name="Computer Science")
        semester = ProgramSemester.objects.create(program=self.program, semester_number=1)
        module = Module.objects.create(code="CS101", name="Foundations", semester_number=1)
        self.mapping = CurriculumModule.objects.create(module=module, program_semester=semester)
        self.configure_term_mapping(self.term, self.program, semester, self.mapping)
        self.login(self.admin, "administrator")

    def configure_term_mapping(self, term, program, semester, mapping):
        term_program, _ = TermProgram.objects.get_or_create(term=term, program=program)
        term_semester, _ = TermProgramSemester.objects.get_or_create(term_program=term_program, program_semester=semester)
        term_module, _ = TermCurriculumModule.objects.get_or_create(term_program_semester=term_semester, curriculum_module=mapping)
        return term_semester, term_module

    def user(self, login, role):
        email = login if "@" in login else login + "@example.invalid"
        user = UserAccount.objects.create_user(email, "Synthetic-Password-482!", display_name=login)
        RoleAssignment.objects.create(user=user, role=role)
        return user

    def login(self, user, role):
        response = self.client.post("/api/v2/auth/login", {"login_id": user.login_id, "password": "Synthetic-Password-482!", "client_kind": "native"}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['data']['access_token']}")

    def place(self, roll="001", section="A", key="phase6-place-key-0001"):
        response = self.client.post("/api/v2/term-placements", {"student_id": str(self.profile.pk), "term_id": str(self.term.pk), "program_id": str(self.program.pk), "semester_number": 1, "roll_number": roll, "section_code": section}, format="json", HTTP_IDEMPOTENCY_KEY=key)
        assert_contract(self, response, "/term-placements", "post")
        return response

    def test_placement_derives_exact_section_roster_and_contract_pages(self):
        created = self.place()
        self.assertEqual(created.status_code, 201, created.content)
        placement_id = created.json()["data"]["id"]
        self.assertEqual(ModuleOffering.objects.count(), 1)
        self.assertEqual(ModuleEnrollment.objects.count(), 1)
        listed = self.client.get(f"/api/v2/term-placements?term_id={self.term.pk}&section_code=A")
        assert_contract(self, listed, "/term-placements", "get")
        detail = self.client.get(f"/api/v2/term-placements/{placement_id}")
        assert_contract(self, detail, "/term-placements/{placement_id}", "get")
        offers = self.client.get(f"/api/v2/module-offerings?term_id={self.term.pk}&section_code=A")
        assert_contract(self, offers, "/module-offerings", "get")
        offer = offers.json()["data"]["results"][0]
        roster = self.client.get(f"/api/v2/module-offerings/{offer['id']}/roster")
        assert_contract(self, roster, "/module-offerings/{offering_id}/roster", "get")
        self.assertEqual(roster.json()["data"]["results"][0]["term_placement_id"], placement_id)
        self.assertEqual(self.client.get(f"/api/v2/module-offerings/{offer['id']}/roster?search=999").json()["data"]["page"]["total"], 0)

    def test_assignment_history_allows_multiple_lecturers_and_lecturer_scoping(self):
        self.place()
        offering = ModuleOffering.objects.get()
        assigned = self.client.post(f"/api/v2/module-offerings/{offering.pk}/assignments", {"lecturer_id": str(self.lecturer_profile.pk), "responsibility_code": "responsible"}, format="json", HTTP_IDEMPOTENCY_KEY="phase6-assign-key-0001")
        assert_contract(self, assigned, "/module-offerings/{offering_id}/assignments", "post")
        self.assertEqual(assigned.status_code, 201, assigned.content)
        second_user = self.user("phase6.lecturer2@example.invalid", "lecturer")
        second_lecturer = LecturerProfile.objects.create(user=second_user, )
        second = self.client.post(f"/api/v2/module-offerings/{offering.pk}/assignments", {"lecturer_id": str(second_lecturer.pk), "responsibility_code": "responsible"}, format="json", HTTP_IDEMPOTENCY_KEY="phase6-assign-key-0003")
        assert_contract(self, second, "/module-offerings/{offering_id}/assignments", "post")
        self.assertEqual(second.status_code, 201, second.content)
        original_profile = self.profile
        student_b = self.user("phase6.student-b", "student")
        self.profile = StudentProfile.objects.create(user=student_b)
        self.place(roll="002", section="B", key="phase6-place-section-b-0001")
        self.profile = original_profile
        self.login(self.lecturer, "lecturer")
        offers = self.client.get("/api/v2/module-offerings")
        assert_contract(self, offers, "/module-offerings", "get")
        self.assertEqual(offers.json()["data"]["page"]["total"], 1)
        roster = self.client.get(f"/api/v2/module-offerings/{offering.pk}/roster")
        assert_contract(self, roster, "/module-offerings/{offering_id}/roster", "get")
        section_b = ModuleOffering.objects.get(section_code="B")
        other_section_roster = self.client.get(f"/api/v2/module-offerings/{section_b.pk}/roster")
        assert_contract(self, other_section_roster, "/module-offerings/{offering_id}/roster", "get")
        self.assertEqual(other_section_roster.status_code, 200, other_section_roster.content)
        self.assertEqual(other_section_roster.json()["data"]["page"]["total"], 1)
        assignments = self.client.get(f"/api/v2/module-offerings/{offering.pk}/assignments")
        assert_contract(self, assignments, "/module-offerings/{offering_id}/assignments", "get")
        self.login(self.admin, "administrator")
        ended = self.client.post(f"/api/v2/teaching-assignments/{assigned.json()['data']['id']}/end", {"reason": "Synthetic reassignment"}, format="json", HTTP_IF_MATCH='"1"', HTTP_IDEMPOTENCY_KEY="phase6-end-key-000001")
        assert_contract(self, ended, "/teaching-assignments/{assignment_id}/end", "post")
        replay = self.client.post(f"/api/v2/teaching-assignments/{assigned.json()['data']['id']}/end", {"reason": "Synthetic reassignment"}, format="json", HTTP_IF_MATCH='"1"', HTTP_IDEMPOTENCY_KEY="phase6-end-key-000001")
        self.assertEqual(replay.json(), ended.json())
        replacement = self.client.post(f"/api/v2/module-offerings/{offering.pk}/assignments", {"lecturer_id": str(self.lecturer_profile.pk), "responsibility_code": "responsible"}, format="json", HTTP_IDEMPOTENCY_KEY="phase6-assign-key-0002")
        self.assertEqual(replacement.status_code, 201, replacement.content)
        self.assertEqual(offering.teaching_assignments.filter(ended_at__isnull=True).count(), 2)

    def test_duplicate_placement_and_unassigned_lecturer_are_rejected(self):
        first = self.place()
        self.assertEqual(first.status_code, 201)
        duplicate = self.place(key="phase6-place-key-0002")
        assert_contract(self, duplicate, "/term-placements", "post")
        self.assertEqual(duplicate.status_code, 409)
        self.login(self.lecturer, "lecturer")
        hidden = self.client.get(f"/api/v2/module-offerings/{ModuleOffering.objects.get().pk}/roster")
        assert_contract(self, hidden, "/module-offerings/{offering_id}/roster", "get")
        self.assertEqual(hidden.status_code, 404)

    def test_placement_requires_term_program_and_semester_setup(self):
        term_two = Term.objects.create(academic_year=self.term.academic_year, term_number=2, start_date="2027-02-01", end_date="2027-06-30")
        response = self.client.post("/api/v2/term-placements", {"student_id": str(self.profile.pk), "term_id": str(term_two.pk), "program_id": str(self.program.pk), "semester_number": 1, "roll_number": "CS-TERM2", "section_code": "A"}, format="json", HTTP_IDEMPOTENCY_KEY="phase6-unconfigured-key-01")
        assert_contract(self, response, "/term-placements", "post")
        self.assertEqual(response.status_code, 400, response.content)
        self.assertFalse(TermPlacement.objects.filter(term=term_two).exists())

    def test_same_module_and_student_are_isolated_by_term_program_and_exact_section(self):
        first = self.place(roll="001", section="A", key="phase6-scope-key-0001")
        self.assertEqual(first.status_code, 201, first.content)
        year = self.term.academic_year
        term_two = Term.objects.create(academic_year=year, term_number=2, start_date="2027-02-01", end_date="2027-06-30")
        other = Program.objects.create(code="CT", name="Computing Technology")
        sem_one = ProgramSemester.objects.create(program=other, semester_number=1)
        other_mapping = CurriculumModule.objects.create(module=self.mapping.module, program_semester=sem_one)
        self.configure_term_mapping(term_two, other, sem_one, other_mapping)
        response = self.client.post("/api/v2/term-placements", {"student_id": str(self.profile.pk), "term_id": str(term_two.pk), "program_id": str(other.pk), "semester_number": 1, "roll_number": "CT-009", "section_code": ""}, format="json", HTTP_IDEMPOTENCY_KEY="phase6-scope-key-0002")
        assert_contract(self, response, "/term-placements", "post")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(ModuleOffering.objects.count(), 2)
        self.assertEqual(ModuleEnrollment.objects.count(), 2)
        first_offer = ModuleOffering.objects.get(term=self.term)
        second_offer = ModuleOffering.objects.get(term=term_two)
        self.assertEqual(first_offer.section_code, "A")
        self.assertEqual(second_offer.section_code, "")
        self.assertNotEqual(first_offer.curriculum_module.program_semester.program_id, second_offer.curriculum_module.program_semester.program_id)

    def test_cs_split_and_ct_cst_unsplit_rosters_stay_distinct(self):
        cohorts = [(self.program, "A"), (self.program, "B")]
        extra_programs = [Program.objects.create(code="CT", name="Computing Technology"), Program.objects.create(code="CST", name="Computer Systems Technology")]
        for program in extra_programs:
            semester = ProgramSemester.objects.create(program=program, semester_number=1)
            mapping = CurriculumModule.objects.create(module=self.mapping.module, program_semester=semester)
            self.configure_term_mapping(self.term, program, semester, mapping)
            cohorts.append((program, ""))
        for index, (program, section) in enumerate(cohorts):
            user = self.user(f"phase6.cohort{index}", "student")
            profile = StudentProfile.objects.create(user=user, )
            response = self.client.post("/api/v2/term-placements", {"student_id": str(profile.pk), "term_id": str(self.term.pk), "program_id": str(program.pk), "semester_number": 1, "roll_number": f"R-{index}", "section_code": section}, format="json", HTTP_IDEMPOTENCY_KEY=f"phase6-cohort-key-{index:04d}")
            assert_contract(self, response, "/term-placements", "post")
            self.assertEqual(response.status_code, 201, response.content)
        offerings = ModuleOffering.objects.order_by("curriculum_module__program_semester__program__code", "section_code")
        self.assertEqual(offerings.count(), 4)
        self.assertEqual(list(offerings.filter(curriculum_module__program_semester__program=self.program).values_list("section_code", flat=True)), ["A", "B"])
        self.assertEqual(list(offerings.filter(curriculum_module__program_semester__program__code__in=["CT", "CST"]).values_list("section_code", flat=True)), ["", ""])
        for offering in offerings:
            roster = self.client.get(f"/api/v2/module-offerings/{offering.pk}/roster")
            assert_contract(self, roster, "/module-offerings/{offering_id}/roster", "get")
            self.assertEqual(roster.json()["data"]["page"]["total"], 1)

    def test_u06_correction_gate_returns_documented_conflict(self):
        placement = self.place().json()["data"]
        response = self.client.post(f"/api/v2/term-placements/{placement['id']}/corrections", {"reason": "Synthetic correction"}, format="json", HTTP_IF_MATCH='"1"', HTTP_IDEMPOTENCY_KEY="phase6-correct-key-001")
        assert_contract(self, response, "/term-placements/{placement_id}/corrections", "post")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "policy_gate")


    def test_directory_and_assignment_only_offerings(self):
        for path, profile in [("/students", self.profile), ("/lecturers", self.lecturer_profile)]:
            response = self.client.get("/api/v2" + path + "?search=phase6")
            assert_contract(self, response, path, "get")
            self.assertEqual(response.json()["data"]["results"][0]["id"], str(profile.pk))
        self.assertEqual(self.client.get("/api/v2/me/offerings").status_code, 403)
        self.login(self.lecturer, "lecturer")
        self.assertEqual(self.client.get("/api/v2/students").status_code, 403)
        response = self.client.get("/api/v2/me/offerings")
        assert_contract(self, response, "/me/offerings", "get")
        self.assertEqual(response.json()["data"]["page"]["total"], 0)

    def test_reconcile_missing_import_roster_is_explicit_additive_and_idempotent(self):
        from academics.rosters import reconcile_rosters
        placement = TermPlacement.objects.create(student=self.profile, term=self.term, program=self.program,
                                                  semester_number=1, section_code="B", roll_number="001")
        self.assertEqual(reconcile_rosters(self.term.pk)["enrollments"], 1)
        self.assertFalse(ModuleOffering.objects.exists())
        self.assertEqual(reconcile_rosters(self.term.pk, apply=True)["enrollments"], 1)
        self.assertEqual(ModuleEnrollment.objects.get(term_placement=placement).module_offering.section_code, "B")
        self.assertEqual(reconcile_rosters(self.term.pk, apply=True)["enrollments"], 0)
        ModuleEnrollment.objects.update(membership_state="ended")
        self.assertEqual(reconcile_rosters(self.term.pk, apply=True)["protected"], 1)
        self.assertFalse(ModuleEnrollment.objects.filter(membership_state="active").exists())
