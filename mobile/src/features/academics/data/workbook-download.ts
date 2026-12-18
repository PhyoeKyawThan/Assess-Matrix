import { File, Paths } from "expo-file-system";
import { shareAsync } from "expo-sharing";

import { workbookMime } from "../domain/workbook";
import { getTemplate } from "./workbook-api";

export async function downloadTemplate() {
  const response = await getTemplate();
  const file = new File(Paths.cache, "academic-setup.xlsx");
  try {
    file.write(new Uint8Array(await response.arrayBuffer()));
    await shareAsync(file.uri, { mimeType: workbookMime });
  } finally {
    if (file.exists) file.delete();
  }
}
