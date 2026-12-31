/* Generated from openapi.json by generate_contract.py. Do not edit by hand. */
export interface components {
  schemas: {
    Id: string;
    DecimalString: string;
    AssessmentMark: string;
    Date: string;
    DateTime: string;
    RoleCode: "administrator" | "student_affairs" | "lecturer" | "student";
    ErrorField: {
  "field": string;
  "message": string;
  "code": string;
};
    ErrorEnvelope: {
  "error": {
  "code": string;
  "detail": string;
  "fields": Array<ErrorField>;
  "request_id": string;
};
};
    Page: {
  "number": number;
  "size": number;
  "total": number;
  "next": string | null;
  "previous": string | null;
};
    Account: {
  "id": Id;
  "login_id": string;
  "display_name": string;
  "email": string;
  "is_active": boolean;
  "active_roles": Array<RoleCode>;
  "revision": number;
};
    Student: {
  "id": Id;
  "account": Account;
  "profile_state": string;
};
    Lecturer: {
  "id": Id;
  "account": Account;
  "profile_state": string;
};
    AcademicYear: {
  "id": Id;
  "label": string;
  "start_date": Date;
  "end_date": Date;
  "state": string;
  "revision": number;
};
    Term: {
  "id": Id;
  "academic_year_id": Id;
  "term_number": 1 | 2;
  "start_date": Date;
  "end_date": Date;
  "setup_revision": number;
  "state": string;
};
    Program: {
  "id": Id;
  "code": string;
  "name": string;
  "is_active": boolean;
  "revision": number;
};
    ProgramSemester: {
  "id": Id;
  "program_id": Id;
  "semester_number": number;
  "is_active": boolean;
  "revision": number;
};
    TermProgram: {
  "id": Id;
  "term_id": Id;
  "program_id": Id;
  "is_active": boolean;
  "revision": number;
};
    TermProgramSemester: {
  "id": Id;
  "term_program_id": Id;
  "program_semester_id": Id;
  "program_id": Id;
  "semester_number": number;
  "is_active": boolean;
  "revision": number;
};
    TermCurriculumModule: {
  "id": Id;
  "term_program_semester_id": Id;
  "curriculum_module_id": Id;
  "module_id": Id;
  "module_code": string;
  "module_name": string;
  "is_active": boolean;
  "revision": number;
};
    ProgramSemesterBulkResult: {
  "created": Array<ProgramSemester>;
  "skipped_existing": Array<number>;
};
    TermCurriculumModuleBulkResult: {
  "created": Array<TermCurriculumModule>;
  "skipped_existing": Array<Id>;
};
    Module: {
  "id": Id;
  "code": string;
  "name": string;
  "semester_number": number;
  "is_active": boolean;
  "revision": number;
};
    CurriculumModule: {
  "id": Id;
  "module_id": Id;
  "program_semester_id": Id;
  "is_active": boolean;
  "revision": number;
};
    TermPlacement: {
  "id": Id;
  "student_id": Id;
  "term_id": Id;
  "program_id": Id;
  "semester_number": number;
  "roll_number": string;
  "section_code": string;
  "state": string;
  "revision": number;
};
    ModuleOffering: {
  "id": Id;
  "term_id": Id;
  "curriculum_module_id": Id;
  "module_code": string;
  "module_name": string;
  "program_id": Id;
  "semester_number": number;
  "section_code": string;
  "state": string;
};
    ModuleEnrollment: {
  "id": Id;
  "module_offering_id": Id;
  "term_placement_id": Id;
  "membership_state": string;
};
    TeachingAssignment: {
  "id": Id;
  "module_offering_id": Id;
  "lecturer_id": Id;
  "responsibility_code": string;
  "assigned_at": DateTime;
  "ended_at": DateTime | unknown;
};
    AssessmentExtension: {
  "id": Id;
  "student_id": Id;
  "assessment_item_id": Id;
  "revised_deadline": DateTime;
  "reason": string;
  "revision": number;
};
    BulkMarkResult: {
  "written_count": number;
  "revision": number;
  "marks": Array<StudentAssessment>;
};
    CsrfToken: {
  "csrf_token": string;
};
    AssessmentCategory: {
  "id": Id;
  "code": string;
  "name": string;
  "is_active": boolean;
  "revision": number;
};
    PlanCategory: {
  "id": Id;
  "assessment_category_id": Id;
  "category_code": string;
  "allocated_marks": AssessmentMark;
  "position": number;
};
    AssessmentPlan: {
  "id": Id;
  "term_id": Id;
  "curriculum_module_id": Id;
  "total_mark": AssessmentMark;
  "scheduled_start_at": DateTime | unknown;
  "scheduled_end_at": DateTime | unknown;
  "state": "draft" | "active" | "retired";
  "revision": number;
  "categories": Array<PlanCategory>;
};
    AssessmentItem: {
  "id": Id;
  "assessment_plan_id": Id;
  "plan_category_id": Id;
  "module_offering_id": Id;
  "item_code": string;
  "item_name": string;
  "distributed_mark": AssessmentMark;
  "mode_code": "online" | "in_person" | "hybrid";
  "opens_at": DateTime | unknown;
  "closes_at": DateTime | unknown;
  "state": "draft" | "published" | "closed" | "cancelled";
  "revision": number;
};
    StudentAssessment: {
  "id": Id;
  "student_id": Id;
  "assessment_item_id": Id;
  "total_mark": AssessmentMark | unknown;
  "grading_state": "ungraded" | "graded" | "missing" | "absent" | "excused" | "late";
  "feedback": string | null;
  "released_at": DateTime | unknown;
  "revision": number;
};
    SubmissionVersion: {
  "id": Id;
  "version_number": number;
  "submitted_at": DateTime;
  "text_payload": string | null;
  "url_payload": string | null;
  "attachment_ids": Array<Id>;
};
    Submission: {
  "id": Id;
  "module_enrollment_id": Id;
  "assessment_item_id": Id;
  "state": string;
  "versions": Array<SubmissionVersion>;
};
    ResultSheet: {
  "id": Id;
  "module_offering_id": Id;
  "version": number;
  "state": "draft" | "submitted" | "returned" | "verified" | "locked";
  "revision": number;
  "locked_at": DateTime | unknown;
};
    FrozenResultItem: {
  "code": string;
  "name": string;
  "category": string;
  "allocated": AssessmentMark;
  "obtained": AssessmentMark;
  "state": string;
};
    ResultSnapshot: {
  "id": Id;
  "result_sheet_id": Id;
  "student_id": Id;
  "module_enrollment_id": Id;
  "evidence_digest": string;
  "created_at": DateTime;
  "publication_id": Id;
  "published_at": DateTime;
  "module_code": string;
  "module_name": string;
  "academic_year": string;
  "term_number": 1 | 2;
  "semester_number": number;
  "program_code": string;
  "section_code": string;
  "roll_number": string;
  "obtained": AssessmentMark;
  "allocated": AssessmentMark;
  "items": Array<FrozenResultItem>;
};
    Publication: {
  "id": Id;
  "term_id": Id;
  "scope_code": string;
  "state": "prepared" | "published";
  "revision": number;
  "published_at": DateTime | unknown;
};
    ImportRowIssue: {
  "sheet": string;
  "row": number;
  "field"?: string | null;
  "code": string;
  "message": string;
};
    ImportCounts: {
  "accounts_created": number;
  "student_profiles_created": number;
  "lecturer_profiles_created": number;
  "term_programs_created": number;
  "term_programs_existing": number;
  "term_program_semesters_created": number;
  "term_program_semesters_existing": number;
  "term_curriculum_modules_created": number;
  "term_curriculum_modules_existing": number;
  "placements_created": number;
  "placements_updated": number;
  "offerings_created": number;
  "enrollments_created": number;
  "assignments_created": number;
};
    ImportBatch: {
  "id": Id;
  "kind": string;
  "term_id": Id | unknown;
  "state": "previewed" | "confirmed" | "rejected" | "expired";
  "expires_at": DateTime;
  "base_revision": number;
  "preview_digest": string;
  "errors": Array<ImportRowIssue>;
  "warnings": Array<ImportRowIssue>;
  "proposed_counts": ImportCounts;
};
    Notification: {
  "id": Id;
  "event_type": string;
  "title": string;
  "body": string;
  "created_at": DateTime;
  "read_at": DateTime | unknown;
};
    Target: {
  "id": Id;
  "scope": string;
  "target_value": DecimalString;
  "revision": number;
};
    Receipt: {
  "id": Id;
  "state": string;
  "created_at": DateTime;
};
    ModuleImportCounts: {
  "modules_created": number;
  "modules_updated": number;
  "modules_unchanged": number;
};
    ModuleImportRow: {
  "row": number;
  "code": string;
  "name": string;
  "semester_number": number;
  "action": "create" | "update" | "unchanged";
  "current_name": string | null;
  "current_semester_number": number | null;
};
    ModuleImportBatch: {
  "id": Id;
  "state": "previewed" | "confirmed" | "expired";
  "expires_at": DateTime;
  "preview_digest": string;
  "errors": Array<ImportRowIssue>;
  "proposed_counts": ModuleImportCounts;
  "rows": Array<ModuleImportRow>;
};
    ModuleImportReceipt: {
  "id": Id;
  "confirmed_at": DateTime;
  "result_counts": ModuleImportCounts;
};
    PeopleImportCounts: {
  "accounts_created": number;
  "student_profiles_created": number;
  "lecturer_profiles_created": number;
  "student_roles_added": number;
  "lecturer_roles_added": number;
  "placements_created": number;
  "placements_updated": number;
  "placements_unchanged": number;
  "source_rows_deduplicated": number;
};
    StudentPeopleImportRow: {
  "source_file": string;
  "sheet": string;
  "source_row": number;
  "display_name": string;
  "email": string | unknown;
  "profile_action": "create" | "add_role_profile" | "reuse";
  "placement_action": "create" | "update" | "unchanged";
  "program_code": string;
  "semester_number": number;
  "section_code": string;
  "roll_number": string;
};
    LecturerPeopleImportRow: {
  "source_file": string;
  "sheet": string;
  "source_row": number;
  "lecturer_name": string;
  "email": string | unknown;
  "profile_action": "create" | "add_role_profile" | "reuse";
};
    PeopleImportRow: StudentPeopleImportRow | LecturerPeopleImportRow;
    PeopleImportBatch: {
  "id": Id;
  "kind": "student_roll_call" | "lecturer_timetable";
  "term_id": Id | unknown;
  "state": "previewed" | "confirmed" | "expired";
  "expires_at": DateTime;
  "preview_digest": string;
  "errors": Array<ImportRowIssue>;
  "warnings": Array<ImportRowIssue>;
  "proposed_counts": PeopleImportCounts;
  "rows": Array<PeopleImportRow>;
};
    PeopleImportReceipt: {
  "id": Id;
  "confirmed_at": DateTime;
  "result_counts": PeopleImportCounts;
};
    AssessmentImportCounts: {
  "plans_created": number;
  "plans_updated": number;
  "plans_unchanged": number;
  "plan_categories_written": number;
  "items_created": number;
  "items_updated": number;
  "items_unchanged": number;
};
    AssessmentImportRow: {
  "source_file": string;
  "sheet": string;
  "row": number;
  "record_type": "plan" | "category" | "item";
  "program_code": string;
  "semester_number": number;
  "module_code": string;
  "section_code": string | null;
  "category_code": string | null;
  "item_code": string | null;
  "item_name": string | null;
  "total_mark": AssessmentMark | unknown;
  "allocated_marks": AssessmentMark | unknown;
  "distributed_mark": AssessmentMark | unknown;
  "mode_code": string | null;
  "scheduled_start_at": DateTime | unknown;
  "scheduled_end_at": DateTime | unknown;
  "opens_at": DateTime | unknown;
  "closes_at": DateTime | unknown;
  "position": number | null;
  "action": "create" | "update" | "unchanged";
};
    AssessmentImportBatch: {
  "id": Id;
  "term_id": Id;
  "state": "previewed" | "confirmed" | "expired";
  "expires_at": DateTime;
  "base_revision": number;
  "preview_digest": string;
  "errors": Array<ImportRowIssue>;
  "warnings": Array<ImportRowIssue>;
  "proposed_counts": AssessmentImportCounts;
  "rows": Array<AssessmentImportRow>;
};
    AssessmentImportReceipt: {
  "id": Id;
  "confirmed_at": DateTime;
  "result_counts": AssessmentImportCounts;
};
    PageAcademicYear: {
  "results": Array<AcademicYear>;
  "page": Page;
};
    DataAcademicYear: {
  "data": AcademicYear;
};
    DataPageAcademicYear: {
  "data": PageAcademicYear;
};
    PageTerm: {
  "results": Array<Term>;
  "page": Page;
};
    DataTerm: {
  "data": Term;
};
    DataPageTerm: {
  "data": PageTerm;
};
    PageProgram: {
  "results": Array<Program>;
  "page": Page;
};
    DataProgram: {
  "data": Program;
};
    DataPageProgram: {
  "data": PageProgram;
};
    PageProgramSemester: {
  "results": Array<ProgramSemester>;
  "page": Page;
};
    DataProgramSemester: {
  "data": ProgramSemester;
};
    DataPageProgramSemester: {
  "data": PageProgramSemester;
};
    PageTermProgram: {
  "results": Array<TermProgram>;
  "page": Page;
};
    DataTermProgram: {
  "data": TermProgram;
};
    DataPageTermProgram: {
  "data": PageTermProgram;
};
    PageTermProgramSemester: {
  "results": Array<TermProgramSemester>;
  "page": Page;
};
    DataTermProgramSemester: {
  "data": TermProgramSemester;
};
    DataPageTermProgramSemester: {
  "data": PageTermProgramSemester;
};
    PageTermCurriculumModule: {
  "results": Array<TermCurriculumModule>;
  "page": Page;
};
    DataTermCurriculumModule: {
  "data": TermCurriculumModule;
};
    DataPageTermCurriculumModule: {
  "data": PageTermCurriculumModule;
};
    PageModule: {
  "results": Array<Module>;
  "page": Page;
};
    DataModule: {
  "data": Module;
};
    DataPageModule: {
  "data": PageModule;
};
    PageCurriculumModule: {
  "results": Array<CurriculumModule>;
  "page": Page;
};
    DataCurriculumModule: {
  "data": CurriculumModule;
};
    DataPageCurriculumModule: {
  "data": PageCurriculumModule;
};
    PageTermPlacement: {
  "results": Array<TermPlacement>;
  "page": Page;
};
    DataTermPlacement: {
  "data": TermPlacement;
};
    DataPageTermPlacement: {
  "data": PageTermPlacement;
};
    PageModuleOffering: {
  "results": Array<ModuleOffering>;
  "page": Page;
};
    DataModuleOffering: {
  "data": ModuleOffering;
};
    DataPageModuleOffering: {
  "data": PageModuleOffering;
};
    PageModuleEnrollment: {
  "results": Array<ModuleEnrollment>;
  "page": Page;
};
    DataModuleEnrollment: {
  "data": ModuleEnrollment;
};
    DataPageModuleEnrollment: {
  "data": PageModuleEnrollment;
};
    PageTeachingAssignment: {
  "results": Array<TeachingAssignment>;
  "page": Page;
};
    DataTeachingAssignment: {
  "data": TeachingAssignment;
};
    DataPageTeachingAssignment: {
  "data": PageTeachingAssignment;
};
    PageAssessmentCategory: {
  "results": Array<AssessmentCategory>;
  "page": Page;
};
    DataAssessmentCategory: {
  "data": AssessmentCategory;
};
    DataPageAssessmentCategory: {
  "data": PageAssessmentCategory;
};
    PageAssessmentPlan: {
  "results": Array<AssessmentPlan>;
  "page": Page;
};
    DataAssessmentPlan: {
  "data": AssessmentPlan;
};
    DataPageAssessmentPlan: {
  "data": PageAssessmentPlan;
};
    PageAssessmentItem: {
  "results": Array<AssessmentItem>;
  "page": Page;
};
    DataAssessmentItem: {
  "data": AssessmentItem;
};
    DataPageAssessmentItem: {
  "data": PageAssessmentItem;
};
    PageStudentAssessment: {
  "results": Array<StudentAssessment>;
  "page": Page;
};
    DataStudentAssessment: {
  "data": StudentAssessment;
};
    DataPageStudentAssessment: {
  "data": PageStudentAssessment;
};
    PageSubmission: {
  "results": Array<Submission>;
  "page": Page;
};
    DataSubmission: {
  "data": Submission;
};
    DataPageSubmission: {
  "data": PageSubmission;
};
    PageResultSheet: {
  "results": Array<ResultSheet>;
  "page": Page;
};
    DataResultSheet: {
  "data": ResultSheet;
};
    DataPageResultSheet: {
  "data": PageResultSheet;
};
    PageResultSnapshot: {
  "results": Array<ResultSnapshot>;
  "page": Page;
};
    DataResultSnapshot: {
  "data": ResultSnapshot;
};
    DataPageResultSnapshot: {
  "data": PageResultSnapshot;
};
    PagePublication: {
  "results": Array<Publication>;
  "page": Page;
};
    DataPublication: {
  "data": Publication;
};
    DataPagePublication: {
  "data": PagePublication;
};
    PageImportBatch: {
  "results": Array<ImportBatch>;
  "page": Page;
};
    DataImportBatch: {
  "data": ImportBatch;
};
    DataPageImportBatch: {
  "data": PageImportBatch;
};
    PageModuleImportBatch: {
  "results": Array<ModuleImportBatch>;
  "page": Page;
};
    DataModuleImportBatch: {
  "data": ModuleImportBatch;
};
    DataPageModuleImportBatch: {
  "data": PageModuleImportBatch;
};
    PagePeopleImportBatch: {
  "results": Array<PeopleImportBatch>;
  "page": Page;
};
    DataPeopleImportBatch: {
  "data": PeopleImportBatch;
};
    DataPagePeopleImportBatch: {
  "data": PagePeopleImportBatch;
};
    PageAssessmentImportBatch: {
  "results": Array<AssessmentImportBatch>;
  "page": Page;
};
    DataAssessmentImportBatch: {
  "data": AssessmentImportBatch;
};
    DataPageAssessmentImportBatch: {
  "data": PageAssessmentImportBatch;
};
    PageNotification: {
  "results": Array<Notification>;
  "page": Page;
};
    DataNotification: {
  "data": Notification;
};
    DataPageNotification: {
  "data": PageNotification;
};
    PageTarget: {
  "results": Array<Target>;
  "page": Page;
};
    DataTarget: {
  "data": Target;
};
    DataPageTarget: {
  "data": PageTarget;
};
    PageAccount: {
  "results": Array<Account>;
  "page": Page;
};
    DataAccount: {
  "data": Account;
};
    DataPageAccount: {
  "data": PageAccount;
};
    PageStudent: {
  "results": Array<Student>;
  "page": Page;
};
    DataStudent: {
  "data": Student;
};
    DataPageStudent: {
  "data": PageStudent;
};
    PageLecturer: {
  "results": Array<Lecturer>;
  "page": Page;
};
    DataLecturer: {
  "data": Lecturer;
};
    DataPageLecturer: {
  "data": PageLecturer;
};
    PageReceipt: {
  "results": Array<Receipt>;
  "page": Page;
};
    DataReceipt: {
  "data": Receipt;
};
    DataPageReceipt: {
  "data": PageReceipt;
};
    PagePlanCategory: {
  "results": Array<PlanCategory>;
  "page": Page;
};
    DataPlanCategory: {
  "data": PlanCategory;
};
    DataPagePlanCategory: {
  "data": PagePlanCategory;
};
    PageAssessmentExtension: {
  "results": Array<AssessmentExtension>;
  "page": Page;
};
    DataAssessmentExtension: {
  "data": AssessmentExtension;
};
    DataPageAssessmentExtension: {
  "data": PageAssessmentExtension;
};
    PageBulkMarkResult: {
  "results": Array<BulkMarkResult>;
  "page": Page;
};
    DataBulkMarkResult: {
  "data": BulkMarkResult;
};
    DataPageBulkMarkResult: {
  "data": PageBulkMarkResult;
};
    PageCsrfToken: {
  "results": Array<CsrfToken>;
  "page": Page;
};
    DataCsrfToken: {
  "data": CsrfToken;
};
    DataPageCsrfToken: {
  "data": PageCsrfToken;
};
    DataProgramSemesterBulkResult: {
  "data": ProgramSemesterBulkResult;
};
    DataTermCurriculumModuleBulkResult: {
  "data": TermCurriculumModuleBulkResult;
};
    DataModuleImportReceipt: {
  "data": ModuleImportReceipt;
};
    DataPeopleImportReceipt: {
  "data": PeopleImportReceipt;
};
    DataAssessmentImportReceipt: {
  "data": AssessmentImportReceipt;
};
    DataSnapshotList: {
  "data": Array<ResultSnapshot>;
};
    DataObject: {
  "data": Record<string, unknown>;
};
    DataPageObject: {
  "data": {
  "results": Array<Record<string, unknown>>;
  "page": Page;
};
};
    LoginResponse: {
  "data": {
  "account": Account;
  "active_role": RoleCode;
  "access_token": string | null;
  "refresh_token": string | null;
  "expires_in": number | null;
  "password_change_required": boolean;
};
};
    DataLoginResponse: LoginResponse;
    RefreshResponse: {
  "data": {
  "access_token": string | null;
  "refresh_token": string | null;
  "expires_in": number | null;
};
};
    DataRefreshResponse: RefreshResponse;
    LoginRequest: {
  "login_id": string;
  "password": string;
  "client_kind": "native" | "browser";
  "role_context"?: RoleCode;
};
    PasswordChangeRequest: {
  "current_password": string;
  "new_password": string;
};
    PasswordResetRequest: {
  "email": string;
};
    PasswordResetConfirmRequest: {
  "token": string;
  "new_password": string;
};
    RefreshRequest: {
  "refresh_token"?: string;
};
    PreferencesRequest: {
  "locale"?: "en" | "my";
  "timezone"?: string;
};
    UserCreateRequest: {
  "email": string;
  "login_id": string;
  "password": string;
  "display_name": string;
  "role": RoleCode;
};
    UserPatchRequest: {
  "display_name"?: string;
  "email"?: string;
};
    ReasonRequest: {
  "reason": string;
};
    AcademicYearWrite: {
  "label": string;
  "start_date": Date;
  "end_date": Date;
  "state"?: string;
};
    TermWrite: {
  "academic_year_id": Id;
  "term_number": 1 | 2;
  "start_date": Date;
  "end_date": Date;
  "state"?: string;
};
    ProgramWrite: {
  "code": string;
  "name": string;
  "is_active"?: boolean;
};
    ProgramSemesterWrite: {
  "program_id": Id;
  "semester_number": number;
  "is_active"?: boolean;
};
    ProgramSemesterBulkRequest: {
  "program_id": Id;
  "semester_numbers": Array<number>;
};
    TermProgramWrite: {
  "term_id": Id;
  "program_id": Id;
};
    TermProgramSemesterWrite: {
  "term_program_id": Id;
  "program_semester_id": Id;
};
    TermCurriculumModuleWrite: {
  "term_program_semester_id": Id;
  "curriculum_module_id": Id;
};
    TermCurriculumModuleBulkRequest: {
  "term_program_semester_id": Id;
  "curriculum_module_ids": Array<Id>;
};
    TermSetupStatusWrite: {
  "is_active": boolean;
};
    ModuleWrite: {
  "code": string;
  "name": string;
  "semester_number": number;
  "is_active"?: boolean;
};
    ModulePatchRequest: {
  "code"?: string;
  "name"?: string;
  "semester_number"?: number;
  "is_active"?: boolean;
};
    CurriculumModuleWrite: {
  "module_id": Id;
  "program_semester_id": Id;
  "is_active"?: boolean;
};
    TermPlacementWrite: {
  "student_id": Id;
  "term_id": Id;
  "program_id": Id;
  "semester_number": number;
  "roll_number": string;
  "section_code"?: string;
};
    PlacementCorrectionRequest: {
  "program_id"?: Id;
  "semester_number"?: number;
  "roll_number"?: string;
  "section_code"?: string;
  "reason": string;
};
    AssignmentWrite: {
  "lecturer_id": Id;
  "responsibility_code": "responsible";
};
    ImportPreviewRequest: {
  "term_id": Id;
  "file": string;
};
    ModuleImportPreviewRequest: {
  "file": string;
};
    ModuleImportConfirmRequest: {
  "preview_digest": string;
};
    PeopleImportPreviewRequest: {
  "kind": "student_roll_call" | "lecturer_timetable";
  "term_id"?: string;
  "files": Array<string>;
};
    MarkImportPreviewRequest: {
  "offering_id": Id;
  "assessment_item_id": Id;
  "file": string;
};
    ImportConfirmRequest: {
  "preview_digest": string;
  "base_revision": number;
};
    AssessmentCategoryWrite: {
  "code": string;
  "name": string;
};
    AssessmentCategoryStatusWrite: {
  "is_active": boolean;
};
    AssessmentPlanWrite: {
  "term_id": Id;
  "curriculum_module_id": Id;
  "total_mark": AssessmentMark;
  "scheduled_start_at"?: DateTime | unknown;
  "scheduled_end_at"?: DateTime | unknown;
};
    PlanCategoriesRequest: {
  "categories": Array<{
  "assessment_category_id": Id;
  "allocated_marks": AssessmentMark;
  "position": number;
}>;
};
    AssessmentItemWrite: {
  "plan_category_id": Id;
  "item_code": string;
  "item_name": string;
  "distributed_mark": AssessmentMark;
  "mode_code": "online" | "in_person" | "hybrid";
  "opens_at"?: DateTime | unknown;
  "closes_at"?: DateTime | unknown;
};
    AssessmentImportPreviewRequest: {
  "term_id": Id;
  "file": string;
};
    AssessmentImportConfirmRequest: {
  "preview_digest": string;
  "base_revision": number;
};
    RevisionActionRequest: {
  "reason"?: string | null;
};
    SubmissionWrite: {
  "text_payload"?: string | null;
  "url_payload"?: string | null;
  "attachment_ids": Array<Id>;
};
    ExtensionWrite: {
  "student_id": Id;
  "revised_deadline": DateTime;
  "reason": string;
};
    AttachmentUploadRequest: {
  "file": string;
};
    BulkMarksRequest: {
  "marks": Array<{
  "student_id": Id;
  "total_mark"?: AssessmentMark | unknown;
  "grading_state": "ungraded" | "graded" | "missing" | "absent" | "excused" | "late";
  "feedback"?: string | null;
}>;
};
    PublicationPrepareRequest: {
  "term_id": Id;
  "scope_code": "term" | "program_semester" | "module_offering";
  "scope_id"?: string;
  "result_sheet_ids": Array<Id>;
};
    TargetWrite: {
  "scope": string;
  "target_value": DecimalString;
};
    DeviceWrite: {
  "provider_token": string;
  "platform_code": "android" | "ios";
};
  };
}

export interface paths {
  "/auth/csrf-token": {
    get: { operationId: "auth_get_csrf_token"; parameters: never; requestBody: never; responses: { "200": DataCsrfToken; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/auth/login": {
    post: { operationId: "auth_login"; parameters: never; requestBody: LoginRequest; responses: { "200": DataLoginResponse; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/me/password": {
    post: { operationId: "auth_change_password"; parameters: { header: { "X-CSRFToken"?: string; }; }; requestBody: PasswordChangeRequest; responses: { "200": DataReceipt; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/auth/refresh": {
    post: { operationId: "auth_refresh"; parameters: never; requestBody: RefreshRequest; responses: { "200": DataRefreshResponse; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/auth/logout": {
    post: { operationId: "auth_logout"; parameters: never; requestBody: never; responses: { "204": void; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/auth/password-reset-requests": {
    post: { operationId: "auth_request_password_reset"; parameters: never; requestBody: PasswordResetRequest; responses: { "200": DataReceipt; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/auth/password-reset-confirmations": {
    post: { operationId: "auth_confirm_password_reset"; parameters: never; requestBody: PasswordResetConfirmRequest; responses: { "200": DataReceipt; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/me": {
    get: { operationId: "accounts_get_me"; parameters: never; requestBody: never; responses: { "200": DataAccount; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/me/preferences": {
    patch: { operationId: "accounts_patch_my_preferences"; parameters: { header: { "If-Match": string; "X-CSRFToken"?: string; }; }; requestBody: PreferencesRequest; responses: { "200": DataReceipt; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/users": {
    get: { operationId: "accounts_list_users"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; "role"?: string; "is_active"?: boolean; }; }; requestBody: never; responses: { "200": DataPageAccount; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    post: { operationId: "accounts_create_user"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: UserCreateRequest; responses: { "201": DataAccount; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/users/{user_id}": {
    get: { operationId: "accounts_get_user"; parameters: { path: { "user_id": string; }; }; requestBody: never; responses: { "200": DataAccount; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    patch: { operationId: "accounts_update_user"; parameters: { path: { "user_id": string; }; header: { "If-Match": string; "X-CSRFToken"?: string; }; }; requestBody: UserPatchRequest; responses: { "200": DataAccount; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/users/{user_id}/activate": {
    post: { operationId: "accounts_activate_user"; parameters: { path: { "user_id": string; }; header: { "If-Match": string; "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: ReasonRequest; responses: { "200": DataReceipt; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/users/{user_id}/deactivate": {
    post: { operationId: "accounts_deactivate_user"; parameters: { path: { "user_id": string; }; header: { "If-Match": string; "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: ReasonRequest; responses: { "200": DataReceipt; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/academic-years": {
    get: { operationId: "academics_list_academic_years"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageAcademicYear; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    post: { operationId: "academics_create_academic_year"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: AcademicYearWrite; responses: { "201": DataAcademicYear; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/academic-years/{resource_id}": {
    get: { operationId: "academics_get_academic_year"; parameters: { path: { "resource_id": string; }; }; requestBody: never; responses: { "200": DataAcademicYear; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    patch: { operationId: "academics_update_academic_year"; parameters: { path: { "resource_id": string; }; header: { "If-Match": string; "X-CSRFToken"?: string; }; }; requestBody: AcademicYearWrite; responses: { "200": DataAcademicYear; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/programs": {
    get: { operationId: "academics_list_programs"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageProgram; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    post: { operationId: "academics_create_program"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: ProgramWrite; responses: { "201": DataProgram; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/programs/{resource_id}": {
    get: { operationId: "academics_get_program"; parameters: { path: { "resource_id": string; }; }; requestBody: never; responses: { "200": DataProgram; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    patch: { operationId: "academics_update_program"; parameters: { path: { "resource_id": string; }; header: { "If-Match": string; "X-CSRFToken"?: string; }; }; requestBody: ProgramWrite; responses: { "200": DataProgram; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/program-semesters": {
    get: { operationId: "academics_list_program_semesters"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageProgramSemester; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    post: { operationId: "academics_create_program_semester"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: ProgramSemesterWrite; responses: { "201": DataProgramSemester; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/program-semesters/{resource_id}": {
    get: { operationId: "academics_get_program_semester"; parameters: { path: { "resource_id": string; }; }; requestBody: never; responses: { "200": DataProgramSemester; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    patch: { operationId: "academics_update_program_semester"; parameters: { path: { "resource_id": string; }; header: { "If-Match": string; "X-CSRFToken"?: string; }; }; requestBody: ProgramSemesterWrite; responses: { "200": DataProgramSemester; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/modules": {
    get: { operationId: "academics_list_modules"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageModule; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    post: { operationId: "academics_create_module"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: ModuleWrite; responses: { "201": DataModule; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/modules/{resource_id}": {
    get: { operationId: "academics_get_module"; parameters: { path: { "resource_id": string; }; }; requestBody: never; responses: { "200": DataModule; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    patch: { operationId: "academics_update_module"; parameters: { path: { "resource_id": string; }; header: { "If-Match": string; "X-CSRFToken"?: string; }; }; requestBody: ModulePatchRequest; responses: { "200": DataModule; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/curriculum-modules": {
    get: { operationId: "academics_list_curriculum_modules"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageCurriculumModule; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    post: { operationId: "academics_create_curriculum_module"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: CurriculumModuleWrite; responses: { "201": DataCurriculumModule; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/curriculum-modules/{resource_id}": {
    get: { operationId: "academics_get_curriculum_module"; parameters: { path: { "resource_id": string; }; }; requestBody: never; responses: { "200": DataCurriculumModule; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    patch: { operationId: "academics_update_curriculum_module"; parameters: { path: { "resource_id": string; }; header: { "If-Match": string; "X-CSRFToken"?: string; }; }; requestBody: CurriculumModuleWrite; responses: { "200": DataCurriculumModule; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/terms": {
    get: { operationId: "academics_list_terms"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; "academic_year_id"?: string; }; }; requestBody: never; responses: { "200": DataPageTerm; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    post: { operationId: "academics_create_term"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: TermWrite; responses: { "201": DataTerm; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/terms/{term_id}": {
    get: { operationId: "academics_get_term"; parameters: { path: { "term_id": string; }; }; requestBody: never; responses: { "200": DataTerm; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    patch: { operationId: "academics_update_term"; parameters: { path: { "term_id": string; }; header: { "If-Match": string; "X-CSRFToken"?: string; }; }; requestBody: TermWrite; responses: { "200": DataTerm; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/program-semesters/bulk": {
    post: { operationId: "academics_bulk_create_program_semesters"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: ProgramSemesterBulkRequest; responses: { "201": DataProgramSemesterBulkResult; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/term-programs": {
    get: { operationId: "academics_list_term_programs"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; "term_id": string; }; }; requestBody: never; responses: { "200": DataPageTermProgram; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    post: { operationId: "academics_create_term_program"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: TermProgramWrite; responses: { "201": DataTermProgram; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/term-programs/{resource_id}": {
    patch: { operationId: "academics_update_term_program"; parameters: { path: { "resource_id": string; }; header: { "If-Match": string; "X-CSRFToken"?: string; }; }; requestBody: TermSetupStatusWrite; responses: { "200": DataTermProgram; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/term-program-semesters": {
    get: { operationId: "academics_list_term_program_semesters"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; "term_program_id": string; }; }; requestBody: never; responses: { "200": DataPageTermProgramSemester; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    post: { operationId: "academics_create_term_program_semester"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: TermProgramSemesterWrite; responses: { "201": DataTermProgramSemester; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/term-program-semesters/{resource_id}": {
    patch: { operationId: "academics_update_term_program_semester"; parameters: { path: { "resource_id": string; }; header: { "If-Match": string; "X-CSRFToken"?: string; }; }; requestBody: TermSetupStatusWrite; responses: { "200": DataTermProgramSemester; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/term-curriculum-modules": {
    get: { operationId: "academics_list_term_curriculum_modules"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; "term_program_semester_id": string; }; }; requestBody: never; responses: { "200": DataPageTermCurriculumModule; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    post: { operationId: "academics_create_term_curriculum_module"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: TermCurriculumModuleWrite; responses: { "201": DataTermCurriculumModule; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/term-curriculum-modules/{resource_id}": {
    patch: { operationId: "academics_update_term_curriculum_module"; parameters: { path: { "resource_id": string; }; header: { "If-Match": string; "X-CSRFToken"?: string; }; }; requestBody: TermSetupStatusWrite; responses: { "200": DataTermCurriculumModule; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/term-curriculum-modules/bulk": {
    post: { operationId: "academics_bulk_create_term_curriculum_modules"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: TermCurriculumModuleBulkRequest; responses: { "201": DataTermCurriculumModuleBulkResult; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/students": {
    get: { operationId: "academics_list_students"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageStudent; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/lecturers": {
    get: { operationId: "academics_list_lecturers"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageLecturer; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/term-placements": {
    get: { operationId: "academics_list_term_placements"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; "term_id": string; "program_id"?: string; "semester_number"?: number; "section_code"?: string; }; }; requestBody: never; responses: { "200": DataPageTermPlacement; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    post: { operationId: "academics_create_term_placement"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: TermPlacementWrite; responses: { "201": DataTermPlacement; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/term-placements/{placement_id}": {
    get: { operationId: "academics_get_term_placement"; parameters: { path: { "placement_id": string; }; }; requestBody: never; responses: { "200": DataTermPlacement; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/term-placements/{placement_id}/corrections": {
    post: { operationId: "academics_correct_term_placement"; parameters: { path: { "placement_id": string; }; header: { "If-Match": string; "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: PlacementCorrectionRequest; responses: { "200": DataTermPlacement; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/module-offerings": {
    get: { operationId: "teaching_list_module_offerings"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; "term_id"?: string; "program_id"?: string; "semester_number"?: number; "section_code"?: string; }; }; requestBody: never; responses: { "200": DataPageModuleOffering; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/me/offerings": {
    get: { operationId: "teaching_list_my_offerings"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageModuleOffering; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/module-offerings/{offering_id}/roster": {
    get: { operationId: "teaching_get_roster"; parameters: { path: { "offering_id": string; }; query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageModuleEnrollment; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/module-offerings/{offering_id}/assignments": {
    post: { operationId: "teaching_create_assignment"; parameters: { path: { "offering_id": string; }; header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: AssignmentWrite; responses: { "201": DataTeachingAssignment; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    get: { operationId: "teaching_list_assignments"; parameters: { path: { "offering_id": string; }; query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageTeachingAssignment; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/teaching-assignments/{assignment_id}/end": {
    post: { operationId: "teaching_end_assignment"; parameters: { path: { "assignment_id": string; }; header: { "If-Match": string; "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: ReasonRequest; responses: { "200": DataTeachingAssignment; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/academic-imports/template": {
    get: { operationId: "imports_get_academic_template"; parameters: { query: { "academic_year_id": string; "term_number": number; }; }; requestBody: never; responses: { "200": string; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/academic-imports/previews": {
    post: { operationId: "imports_preview_academic_workbook"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: ImportPreviewRequest; responses: { "201": DataImportBatch; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/academic-imports/{batch_id}": {
    get: { operationId: "imports_get_academic_batch"; parameters: { path: { "batch_id": string; }; }; requestBody: never; responses: { "200": DataImportBatch; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/academic-imports/{batch_id}/confirm": {
    post: { operationId: "imports_confirm_academic_batch"; parameters: { path: { "batch_id": string; }; header: { "If-Match": string; "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: ImportConfirmRequest; responses: { "200": DataReceipt; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/terms/{term_id}/import-history": {
    get: { operationId: "imports_list_term_history"; parameters: { path: { "term_id": string; }; query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageImportBatch; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/module-import-previews": {
    post: { operationId: "imports_preview_module_catalog"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: ModuleImportPreviewRequest; responses: { "201": DataModuleImportBatch; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    get: { operationId: "imports_list_module_catalog_previews"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageModuleImportBatch; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/module-import-previews/{batch_id}": {
    get: { operationId: "imports_get_module_catalog_preview"; parameters: { path: { "batch_id": string; }; }; requestBody: never; responses: { "200": DataModuleImportBatch; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/module-import-previews/{batch_id}/confirm": {
    post: { operationId: "imports_confirm_module_catalog"; parameters: { path: { "batch_id": string; }; header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: ModuleImportConfirmRequest; responses: { "200": DataModuleImportReceipt; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/people-import-previews": {
    post: { operationId: "imports_preview_people_workbook"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: PeopleImportPreviewRequest; responses: { "201": DataPeopleImportBatch; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    get: { operationId: "imports_list_people_workbooks"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; "kind"?: string; }; }; requestBody: never; responses: { "200": DataPagePeopleImportBatch; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/people-import-previews/{batch_id}": {
    get: { operationId: "imports_get_people_workbook"; parameters: { path: { "batch_id": string; }; }; requestBody: never; responses: { "200": DataPeopleImportBatch; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/people-import-previews/{batch_id}/confirm": {
    post: { operationId: "imports_confirm_people_workbook"; parameters: { path: { "batch_id": string; }; header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: ModuleImportConfirmRequest; responses: { "200": DataPeopleImportReceipt; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/assessment-categories": {
    get: { operationId: "assessments_list_categories"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageAssessmentCategory; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    post: { operationId: "assessments_create_category"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: AssessmentCategoryWrite; responses: { "201": DataAssessmentCategory; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/assessment-categories/{category_id}": {
    patch: { operationId: "assessments_update_category_status"; parameters: { path: { "category_id": string; }; header: { "If-Match": string; "X-CSRFToken"?: string; }; }; requestBody: AssessmentCategoryStatusWrite; responses: { "200": DataAssessmentCategory; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/assessment-plans": {
    get: { operationId: "assessments_list_plans"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; "term_id"?: string; "curriculum_module_id"?: string; }; }; requestBody: never; responses: { "200": DataPageAssessmentPlan; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    post: { operationId: "assessments_create_plan"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: AssessmentPlanWrite; responses: { "201": DataAssessmentPlan; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/assessment-plans/{plan_id}": {
    get: { operationId: "assessments_get_plan"; parameters: { path: { "plan_id": string; }; }; requestBody: never; responses: { "200": DataAssessmentPlan; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    patch: { operationId: "assessments_update_plan"; parameters: { path: { "plan_id": string; }; header: { "If-Match": string; "X-CSRFToken"?: string; }; }; requestBody: AssessmentPlanWrite; responses: { "200": DataAssessmentPlan; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/assessment-plans/{plan_id}/categories": {
    put: { operationId: "assessments_replace_plan_categories"; parameters: { path: { "plan_id": string; }; header: { "If-Match": string; "X-CSRFToken"?: string; }; }; requestBody: PlanCategoriesRequest; responses: { "200": DataAssessmentPlan; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    get: { operationId: "assessments_list_plan_categories"; parameters: { path: { "plan_id": string; }; query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPagePlanCategory; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/assessment-plans/{plan_id}/activate": {
    post: { operationId: "assessments_activate_plan"; parameters: { path: { "plan_id": string; }; header: { "If-Match": string; "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: RevisionActionRequest; responses: { "200": DataAssessmentPlan; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/module-offerings/{offering_id}/assessment-items": {
    get: { operationId: "assessments_list_items"; parameters: { path: { "offering_id": string; }; query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageAssessmentItem; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    post: { operationId: "assessments_create_item"; parameters: { path: { "offering_id": string; }; header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: AssessmentItemWrite; responses: { "201": DataAssessmentItem; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/assessment-items/{item_id}": {
    get: { operationId: "assessments_get_item"; parameters: { path: { "item_id": string; }; }; requestBody: never; responses: { "200": DataAssessmentItem; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    patch: { operationId: "assessments_update_item"; parameters: { path: { "item_id": string; }; header: { "If-Match": string; "X-CSRFToken"?: string; }; }; requestBody: AssessmentItemWrite; responses: { "200": DataAssessmentItem; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/assessment-items/{item_id}/publish": {
    post: { operationId: "assessments_publish_item"; parameters: { path: { "item_id": string; }; header: { "If-Match": string; "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: RevisionActionRequest; responses: { "200": DataAssessmentItem; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/assessment-items/{item_id}/cancel": {
    post: { operationId: "assessments_cancel_item"; parameters: { path: { "item_id": string; }; header: { "If-Match": string; "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: ReasonRequest; responses: { "200": DataAssessmentItem; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/terms/{term_id}/assessment-import-template": {
    get: { operationId: "assessments_download_import_template"; parameters: { path: { "term_id": string; }; }; requestBody: never; responses: { "200": string; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/assessment-import-previews": {
    post: { operationId: "assessments_preview_import"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: AssessmentImportPreviewRequest; responses: { "201": DataAssessmentImportBatch; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/assessment-import-previews/{batch_id}/confirm": {
    post: { operationId: "assessments_confirm_import"; parameters: { path: { "batch_id": string; }; header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: AssessmentImportConfirmRequest; responses: { "200": DataAssessmentImportReceipt; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/me/tasks": {
    get: { operationId: "submissions_list_my_tasks"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageAssessmentItem; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/me/submissions": {
    get: { operationId: "submissions_list_my_submissions"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageSubmission; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/assessment-items/{item_id}/submissions": {
    get: { operationId: "submissions_list_item_submissions"; parameters: { path: { "item_id": string; }; query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageSubmission; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    post: { operationId: "submissions_create_submission"; parameters: { path: { "item_id": string; }; header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: SubmissionWrite; responses: { "201": DataSubmission; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/submissions/{submission_id}/versions": {
    get: { operationId: "submissions_list_versions"; parameters: { path: { "submission_id": string; }; query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageObject; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/submission-versions/{version_id}/attachments": {
    post: { operationId: "submissions_create_attachment"; parameters: { path: { "version_id": string; }; header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: AttachmentUploadRequest; responses: { "201": DataReceipt; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/attachments/{attachment_id}/download": {
    get: { operationId: "submissions_download_attachment"; parameters: { path: { "attachment_id": string; }; }; requestBody: never; responses: { "200": string; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/assessment-items/{item_id}/extensions": {
    get: { operationId: "submissions_list_extensions"; parameters: { path: { "item_id": string; }; query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageAssessmentExtension; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    post: { operationId: "submissions_create_extension"; parameters: { path: { "item_id": string; }; header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: ExtensionWrite; responses: { "200": DataReceipt; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/assessment-extensions/{extension_id}": {
    patch: { operationId: "submissions_update_extension"; parameters: { path: { "extension_id": string; }; header: { "If-Match": string; "X-CSRFToken"?: string; }; }; requestBody: ExtensionWrite; responses: { "200": DataAssessmentExtension; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/assessment-items/{item_id}/markbook": {
    get: { operationId: "marking_get_markbook"; parameters: { path: { "item_id": string; }; query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageStudentAssessment; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/assessment-items/{item_id}/marks": {
    put: { operationId: "marking_write_marks"; parameters: { path: { "item_id": string; }; header: { "If-Match": string; "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: BulkMarksRequest; responses: { "200": DataBulkMarkResult; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/assessment-items/{item_id}/marks/release": {
    post: { operationId: "marking_release_marks"; parameters: { path: { "item_id": string; }; header: { "If-Match": string; "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: RevisionActionRequest; responses: { "200": DataReceipt; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/module-offerings/{offering_id}/markbook-template": {
    get: { operationId: "marking_get_template"; parameters: { path: { "offering_id": string; }; }; requestBody: never; responses: { "200": string; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/mark-import-previews": {
    post: { operationId: "marking_preview_import"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: MarkImportPreviewRequest; responses: { "201": DataImportBatch; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/mark-import-previews/{batch_id}/confirm": {
    post: { operationId: "marking_confirm_import"; parameters: { path: { "batch_id": string; }; header: { "If-Match": string; "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: ImportConfirmRequest; responses: { "200": DataReceipt; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/me/marks": {
    get: { operationId: "marking_list_my_marks"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageStudentAssessment; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/module-offerings/{offering_id}/result-sheets": {
    get: { operationId: "results_list_sheets"; parameters: { path: { "offering_id": string; }; query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageResultSheet; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    post: { operationId: "results_create_sheet"; parameters: { path: { "offering_id": string; }; header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: never; responses: { "201": DataResultSheet; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/result-sheets/{sheet_id}/submit": {
    post: { operationId: "results_submit_sheet"; parameters: { path: { "sheet_id": string; }; header: { "If-Match": string; "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: RevisionActionRequest; responses: { "200": DataResultSheet; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/result-sheets/{sheet_id}/return": {
    post: { operationId: "results_return_sheet"; parameters: { path: { "sheet_id": string; }; header: { "If-Match": string; "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: RevisionActionRequest; responses: { "200": DataResultSheet; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/result-sheets/{sheet_id}/verify": {
    post: { operationId: "results_verify_sheet"; parameters: { path: { "sheet_id": string; }; header: { "If-Match": string; "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: RevisionActionRequest; responses: { "200": DataResultSheet; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/result-sheets/{sheet_id}/lock": {
    post: { operationId: "results_lock_sheet"; parameters: { path: { "sheet_id": string; }; header: { "If-Match": string; "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: RevisionActionRequest; responses: { "200": DataResultSheet; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/publications": {
    get: { operationId: "results_list_publications"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPagePublication; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/publications/previews": {
    post: { operationId: "results_prepare_publication"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: PublicationPrepareRequest; responses: { "201": DataPublication; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/publications/{publication_id}": {
    get: { operationId: "results_get_publication"; parameters: { path: { "publication_id": string; }; }; requestBody: never; responses: { "200": DataPublication; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/publications/{publication_id}/publish": {
    post: { operationId: "results_publish"; parameters: { path: { "publication_id": string; }; header: { "If-Match": string; "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: RevisionActionRequest; responses: { "200": DataPublication; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/publications/{publication_id}/exports": {
    get: { operationId: "results_export_publication"; parameters: { path: { "publication_id": string; }; query: { "format": string; }; }; requestBody: never; responses: { "200": string; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/me/results": {
    get: { operationId: "results_list_my_results"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageResultSnapshot; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/me/progress": {
    get: { operationId: "analytics_get_my_progress"; parameters: { query: { "offering_id"?: string; }; }; requestBody: never; responses: { "200": DataObject; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/me/history": {
    get: { operationId: "analytics_get_my_history"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageTermPlacement; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/module-offerings/{offering_id}/analytics": {
    get: { operationId: "analytics_get_offering"; parameters: { path: { "offering_id": string; }; query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageObject; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/me/targets": {
    get: { operationId: "analytics_list_my_targets"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageTarget; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
    post: { operationId: "analytics_create_target"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: TargetWrite; responses: { "201": DataTarget; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/me/targets/{target_id}": {
    patch: { operationId: "analytics_update_target"; parameters: { path: { "target_id": string; }; header: { "If-Match": string; "X-CSRFToken"?: string; }; }; requestBody: TargetWrite; responses: { "200": DataTarget; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/me/notifications": {
    get: { operationId: "notifications_list_mine"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; }; }; requestBody: never; responses: { "200": DataPageNotification; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/notifications/{notification_id}/read": {
    post: { operationId: "notifications_mark_read"; parameters: { path: { "notification_id": string; }; header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: never; responses: { "200": DataNotification; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/me/notifications/read-all": {
    post: { operationId: "notifications_mark_all_read"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: never; responses: { "200": DataReceipt; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/me/devices": {
    post: { operationId: "notifications_register_device"; parameters: { header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: DeviceWrite; responses: { "200": DataReceipt; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/me/devices/{device_id}": {
    delete: { operationId: "notifications_revoke_device"; parameters: { path: { "device_id": string; }; header: { "Idempotency-Key": string; "X-CSRFToken"?: string; }; }; requestBody: never; responses: { "204": void; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/audit-events": {
    get: { operationId: "operations_list_audit_events"; parameters: { query: { "page"?: number; "page_size"?: number; "search"?: string; "target_type"?: string; "target_id"?: string; }; }; requestBody: never; responses: { "200": DataPageObject; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/health/live": {
    get: { operationId: "operations_health_live"; parameters: never; requestBody: never; responses: { "200": DataReceipt; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
  "/health/ready": {
    get: { operationId: "operations_health_ready"; parameters: never; requestBody: never; responses: { "200": DataObject; "400": ErrorEnvelope; "401": ErrorEnvelope; "403": ErrorEnvelope; "404": ErrorEnvelope; "409": ErrorEnvelope; "413": ErrorEnvelope; "415": ErrorEnvelope; "429": ErrorEnvelope; "503": ErrorEnvelope; }; };
  };
}
