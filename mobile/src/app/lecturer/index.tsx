import { CatalogScreen } from "@/features/academics/presentation/catalog-screen";

export default function LecturerRoute() {
  return <CatalogScreen title="My modules" sections={["module-offerings", "module-enrollments"]} readOnly />;
}
