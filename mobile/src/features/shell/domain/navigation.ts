import type { IconName } from "@/shared/components/icon";

import type { Role } from "@/features/auth/domain/types";

export type NavItem = { label: string; href: string; icon: IconName; mobileHeader?: boolean; webOnly?: boolean };

export const NAV_BY_ROLE: Record<Role, NavItem[]> = {
  ADMIN: [
    { label: "Overview", href: "/admin", icon: "overview" },
    { label: "Users", href: "/admin/users", icon: "users" },
    { label: "Students", href: "/admin/students", icon: "students", webOnly: true },
    { label: "Curriculum", href: "/admin/curriculum", icon: "academics" },
    { label: "Calendar and sections", href: "/admin/calendar", icon: "calendar" },
    { label: "Yearly lecturer assignments", href: "/admin/yearly-lecturers", icon: "teaching", webOnly: true },
    { label: "Modules", href: "/admin/modules", icon: "modules", mobileHeader: true },
    { label: "Teaching", href: "/admin/teaching", icon: "teaching" },
  ],
  LECTURER: [
    { label: "My modules", href: "/lecturer", icon: "teaching" },
    { label: "Assessments", href: "/lecturer/assessments", icon: "assessments" },
    { label: "Result sheets", href: "/lecturer/markbook", icon: "results" },
    { label: "Analytics", href: "/lecturer/analytics", icon: "analytics" },
  ],
  STUDENT_AFFAIRS: [
    { label: "Enrollment", href: "/student-affairs", icon: "enrollment" },
    { label: "Student history", href: "/student-affairs/students", icon: "history", webOnly: true },
    { label: "Modules", href: "/student-affairs/modules", icon: "modules", mobileHeader: true },
    { label: "Progression", href: "/student-affairs/progression", icon: "prepare" },
    { label: "Prepare Next Term", href: "/student-affairs/prepare-next-term", icon: "calendar", webOnly: true },
    { label: "Verification", href: "/student-affairs/verification", icon: "verification" },
    { label: "Reports", href: "/student-affairs/reports", icon: "reports" },
  ],
  STUDENT: [
    { label: "Home", href: "/student", icon: "overview" },
    { label: "Tasks", href: "/student/tasks", icon: "tasks" },
    { label: "Progress", href: "/student/progress", icon: "progress" },
    { label: "More", href: "/student/more", icon: "more" },
  ],
};
