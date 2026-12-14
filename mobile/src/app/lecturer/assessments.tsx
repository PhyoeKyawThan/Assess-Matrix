import { View } from "react-native";

import { CatalogScreen } from "@/features/academics/presentation/catalog-screen";
import { Markbook } from "@/features/marking/presentation/markbook";
import { LecturerItemWorkspace } from "@/features/submissions/presentation/submission-workspace";
import { spacing } from "@/shared/theme/tokens";

export default function Route() {
  return <CatalogScreen title="Assessments"
    sections={["assessment-plans", "assessment-categories", "assessment-items", "assessment-extensions"]}
    recordDetails={(resource, row) => resource === "assessment-items"
      ? <View key={row.id} style={{ gap: spacing.lg }}>
        <LecturerItemWorkspace
          itemId={row.id}
          draftCategoryId={row.state === "DRAFT" && typeof row.category_id === "string" ? row.category_id : undefined}
        />
        <Markbook itemId={row.id} itemState={String(row.state)} />
      </View>
      : null} />;
}
