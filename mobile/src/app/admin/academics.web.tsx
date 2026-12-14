import { AcademicSetup } from "@/features/academics/presentation/curriculum-editor";
import { YearlyLecturers } from "@/features/academics/presentation/yearly-lecturers";

export default function Route() {
  return <AcademicSetup yearlyLecturers={<YearlyLecturers />} />;
}
