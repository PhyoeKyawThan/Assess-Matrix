import type { Role } from "../types";
import { WorkspacePage } from "../workspace";
import { StudentHistory, StudentMarks, StudentProgress, StudentResults, StudentTargets, StudentTasks } from "./student";
import { Inbox } from "./inbox";
import { AssessmentWorkspace } from "./staff";
import { Markbook, SubmissionsWorkspace } from "./marking";
import { AnalyticsWorkspace, ResultsWorkspace } from "./results";
import { Empty } from "./ui";

export function RolePage({ role, section }: { role: Role; section: string }) {
  if (section === "inbox") return <Inbox />;
  if (role === "student") {
    if (section === "overview") return <StudentProgress />;
    if (section === "tasks") return <StudentTasks />;
    if (section === "marks") return <StudentMarks />;
    if (section === "results") return <StudentResults />;
    if (section === "history") return <StudentHistory />;
    if (section === "targets") return <StudentTargets />;
    if (section === "profile") return <WorkspacePage role={role} section={section} />;
    return <Empty>This workspace is not available to your role.</Empty>;
  }
  if (section === "assessments") return <AssessmentWorkspace role={role} />;
  if (section === "submissions") return <SubmissionsWorkspace role={role} />;
  if (section === "results") return <ResultsWorkspace role={role} />;
  if (section === "analytics") return <AnalyticsWorkspace role={role} />;
  if (section === "markbook") return role === "lecturer" ? <Markbook /> : <Empty>Mark entry is restricted to assigned lecturers.</Empty>;
  const available = role === "lecturer" ? ["overview","teaching","profile"] : role === "student_affairs" ? ["overview","academic","placements","teaching","imports","audit","profile"] : ["overview","accounts","students","lecturers","academic","modules","placements","teaching","imports","audit","profile"];
  if (!available.includes(section)) return <Empty>This workspace is not available to your role.</Empty>;
  return <WorkspacePage role={role} section={section} />;
}
