import { PageHeading } from "@/shared/components/workspace";
import { View } from "react-native";

import { spacing } from "@/shared/theme/tokens";

import { CatalogScreen } from "./catalog-screen";
import { SetupHierarchy } from "./setup-hierarchy";

export function CalendarPage() {
  return <View style={{ gap: spacing.lg }}>
    <PageHeading title="Academic calendar" subtitle="Keep the academic year and both term dates in one place." />
    <SetupHierarchy active="/admin/calendar" />
    <CatalogScreen embedded title="Academic calendar" sections={["academic-years", "academic-periods"]} />
  </View>;
}
