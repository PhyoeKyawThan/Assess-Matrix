import type { Role } from "@/features/auth/domain/types";

export type NavItem = { label: string; href: string; mobileHeader?: boolean; webOnly?: boolean };

export const NAV_BY_ROLE: Record<Role, NavItem[]> = {
  ADMIN: [
    { label: "Overview", href: "/admin" },
    { label: "Users", href: "/admin/users" },
    { label: "Students", href: "/admin/students", webOnly: true },
    { label: "Academics", href: "/admin/academics" },
    { label: "Modules", href: "/admin/modules", mobileHeader: true },
    { label: "Teaching", href: "/admin/teaching" },
  ],
  LECTURER: [
    { label: "My modules", href: "/lecturer" },
    { label: "Assessments", href: "/lecturer/assessments" },
    { label: "Result sheets", href: "/lecturer/markbook" },
    { label: "Analytics", href: "/lecturer/analytics" },
  ],
  STUDENT_AFFAIRS: [
    { label: "Enrollment", href: "/student-affairs" },
    { label: "Student history", href: "/student-affairs/students", webOnly: true },
    { label: "Modules", href: "/student-affairs/modules", mobileHeader: true },
    { label: "Progression", href: "/student-affairs/progression" },
    { label: "Prepare Next Term", href: "/student-affairs/prepare-next-term", webOnly: true },
    { label: "Verification", href: "/student-affairs/verification" },
    { label: "Reports", href: "/student-affairs/reports" },
  ],
  STUDENT: [
    { label: "Home", href: "/student" },
    { label: "Tasks", href: "/student/tasks" },
    { label: "Progress", href: "/student/progress" },
    { label: "More", href: "/student/more" },
  ],
};
