import type { Role } from "@/features/auth/domain/types";

export type NavItem = { label: string; href: string };

export const NAV_BY_ROLE: Record<Role, NavItem[]> = {
  ADMIN: [
    { label: "Overview", href: "/admin" },
    { label: "Users", href: "/admin/users" },
    { label: "Academics", href: "/admin/academics" },
    { label: "Teaching", href: "/admin/teaching" },
  ],
  LECTURER: [
    { label: "My modules", href: "/lecturer" },
    { label: "Assessments", href: "/lecturer/assessments" },
    { label: "Markbook", href: "/lecturer/markbook" },
    { label: "Inbox", href: "/lecturer/inbox" },
  ],
  STUDENT_AFFAIRS: [
    { label: "Enrollment", href: "/student-affairs" },
    { label: "Progression", href: "/student-affairs/progression" },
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
