import { useEffect, useState } from "react";

import { listChoices } from "@/features/academics/data/catalog-api";
import { problem } from "@/features/academics/presentation/web-placement";
import type {
  AssessmentCategoriesRecord, AssessmentExtensionsRecord, AssessmentPlansRecord, Item, ModuleOfferingsRecord,
} from "@/shared/api/generated";

export async function loadCatalog(includeExtensions: boolean) {
  const [offerings, plans, categories, items, extensions] = await Promise.all([
    listChoices<ModuleOfferingsRecord>("module-offerings"),
    listChoices<AssessmentPlansRecord>("assessment-plans"),
    listChoices<AssessmentCategoriesRecord>("assessment-categories"),
    listChoices<Item>("assessment-items"),
    includeExtensions ? listChoices<AssessmentExtensionsRecord>("assessment-extensions") : [],
  ]);
  return { offerings, plans, categories, items, extensions };
}

export type LecturerCatalog = Awaited<ReturnType<typeof loadCatalog>>;

export function offeringForItem(catalog: LecturerCatalog, item: Item) {
  const category = catalog.categories.find((row) => row.id === item.category_id);
  return catalog.plans.find((row) => row.id === category?.assessment_plan_id)?.module_offering_id;
}

export function useLecturerCatalog(includeExtensions = false) {
  const [catalog, setCatalog] = useState<LecturerCatalog>();
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    let active = true;
    void loadCatalog(includeExtensions).then((result) => { if (active) setCatalog(result); })
      .catch((caught: unknown) => { if (active) setError(problem(caught)); });
    return () => { active = false; };
  }, [includeExtensions, revision]);

  function reload() {
    setCatalog(undefined);
    setError("");
    setRevision((value) => value + 1);
  }

  return { catalog, error, reload };
}
