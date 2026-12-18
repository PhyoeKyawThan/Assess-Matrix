import { getTemplate } from "./workbook-api";

export async function downloadTemplate() {
  const response = await getTemplate();
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = "academic-setup.xlsx";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
