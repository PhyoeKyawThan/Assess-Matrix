import type { IconName } from "@/shared/components/icon";

import type { Role } from "@/features/auth/domain/types";

export type NavItem = { label: string; href: string; icon: IconName; mobileHeader?: boolean };

export const NAV_BY_ROLE: Record<Role, NavItem[]> = {
  ADMIN: [
    { label: "Overview", href: "/admin", icon: "overview" },
    { label: "Users", href: "/admin/users", icon: "users" },
    { label: "Students", href: "/admin/students", icon: "students" },
    { label: "Academic setup", href: "/admin/academic-setup", icon: "upload" },
    { label: "Academic calendar", href: "/admin/calendar", icon: "calendar" },
    { label: "Module assignments", href: "/admin/yearly-lecturers", icon: "teaching" },
    { label: "Enrollment", href: "/admin/enrollment", icon: "enrollment" },
    { label: "Prepare Next Term", href: "/admin/prepare-next-term", icon: "calendar" },
    { label: "Modules", href: "/admin/modules", icon: "modules", mobileHeader: true },
    { label: "Teaching", href: "/admin/teaching", icon: "teaching" },
    { label: "Verification", href: "/admin/verification", icon: "verification" },
  ],
  LECTURER: [
    { label: "My modules", href: "/lecturer", icon: "teaching" },
    { label: "Assessments", href: "/lecturer/assessments", icon: "assessments" },
    { label: "Result sheets", href: "/lecturer/markbook", icon: "results" },
    { label: "Analytics", href: "/lecturer/analytics", icon: "analytics" },
  ],
  STUDENT_AFFAIRS: [
    { label: "Enrollment", href: "/student-affairs", icon: "enrollment" },
    { label: "Student history", href: "/student-affairs/students", icon: "history" },
    { label: "Modules", href: "/student-affairs/modules", icon: "modules", mobileHeader: true },
    { label: "Progression", href: "/student-affairs/progression", icon: "prepare" },
    { label: "Prepare Next Term", href: "/student-affairs/prepare-next-term", icon: "calendar" },
    { label: "Verification", href: "/student-affairs/verification", icon: "verification" },
    { label: "Result publication", href: "/student-affairs/publication", icon: "results" },
    { label: "Reports", href: "/student-affairs/reports", icon: "reports" },
  ],
  STUDENT: [
    { label: "Home", href: "/student", icon: "overview" },
    { label: "Tasks", href: "/student/tasks", icon: "tasks" },
    { label: "Progress", href: "/student/progress", icon: "progress" },
    { label: "Official results", href: "/student/results", icon: "results" },
    { label: "More", href: "/student/more", icon: "more" },
  ],
};

const compactLabels: Record<string, string> = {
  "Academic setup": "Setup", "Academic calendar": "Calendar", "Student history": "History",
  "Prepare Next Term": "Next term", "Official results": "Results", "Result sheets": "Markbook",
};

export function compactLabel(item: NavItem) {
  return compactLabels[item.label] ?? item.label;
}
