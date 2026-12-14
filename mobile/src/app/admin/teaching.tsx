import { CatalogScreen } from "@/features/academics/presentation/catalog-screen";

export default function TeachingRoute() {
  return <CatalogScreen title="Teaching" sections={["module-offerings", "teaching-assignments", "module-enrollments"]} />;
}
