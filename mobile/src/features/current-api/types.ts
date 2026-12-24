export type Role = "administrator" | "student_affairs" | "lecturer" | "student";

export type Account = {
  id: string;
  login_id: string;
  display_name: string;
  email: string;
  is_active: boolean;
  active_roles: Role[];
  revision: number;
};

export type SessionUser = Account & {
  role: Role;
  password_change_required: boolean;
};

export type Page<T> = {
  results: T[];
  page: { number: number; size: number; total: number; next: string | null; previous: string | null };
};

export type Envelope<T> = { data: T };

export type Term = {
  id: string;
  academic_year_id: string;
  term_number: number;
  start_date: string;
  end_date: string;
  setup_revision: number;
  state: string;
};

export type Offering = {
  id: string;
  term_id: string;
  curriculum_module_id: string;
  module_code: string;
  module_name: string;
  program_id: string;
  semester_number: number;
  section_code: string;
  state: string;
};

export type Placement = {
  id: string;
  student_id: string;
  term_id: string;
  program_id: string;
  semester_number: number;
  roll_number: string;
  section_code: string;
  state: string;
  revision: number;
};

export type Assignment = {
  id: string;
  module_offering_id: string;
  lecturer_id: string;
  responsibility_code: string;
  assigned_at: string;
  ended_at: string | null;
};

export type ImportPreview = {
  id: string;
  kind: string;
  term_id: string | null;
  state: string;
  expires_at: string;
  base_revision: number;
  preview_digest: string;
  errors: { sheet: string; row: number; field: string | null; code: string; message: string }[];
  warnings: { sheet: string; row: number; field: string | null; code: string; message: string }[];
  proposed_counts: Record<string, number>;
};
