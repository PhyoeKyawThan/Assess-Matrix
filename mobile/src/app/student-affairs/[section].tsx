import { useLocalSearchParams } from "expo-router";
import { WorkspacePage } from "@/features/current-api/workspace";
export default function Page() { const { section } = useLocalSearchParams<{ section: string }>(); return <WorkspacePage role="student_affairs" section={section ?? "overview"} />; }
