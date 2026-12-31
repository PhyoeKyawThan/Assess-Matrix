import { useLocalSearchParams } from "expo-router";
import { RolePage } from "@/features/current-api/workflows/router";
export default function Page() { const { section } = useLocalSearchParams<{ section: string }>(); return <RolePage role="student_affairs" section={section ?? "overview"} />; }
