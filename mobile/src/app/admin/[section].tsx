import { useLocalSearchParams } from "expo-router";
import { RolePage } from "@/features/current-api/workflows/router";
export default function Page() { const { section } = useLocalSearchParams<{ section: string }>(); return <RolePage role="administrator" section={section ?? "overview"} />; }
