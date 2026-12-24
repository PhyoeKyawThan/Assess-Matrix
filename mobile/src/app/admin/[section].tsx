import { useLocalSearchParams } from "expo-router";
import { WorkspacePage } from "@/features/current-api/workspace";
export default function Page() { const { section } = useLocalSearchParams<{ section: string }>(); return <WorkspacePage role="administrator" section={section ?? "overview"} />; }
