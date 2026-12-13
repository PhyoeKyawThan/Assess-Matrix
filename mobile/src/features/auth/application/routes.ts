import type { Role } from "../domain/types";

export const HOME_BY_ROLE: Record<Role, string> = {
  ADMIN: "/admin",
  LECTURER: "/lecturer",
  STUDENT_AFFAIRS: "/student-affairs",
  STUDENT: "/student",
};
