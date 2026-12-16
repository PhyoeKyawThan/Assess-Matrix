import type { ReactElement } from "react";
import { expect, it, vi } from "vitest";

import { AcademicSetup } from "./curriculum-editor";
import { I18nProvider } from "@/shared/i18n/i18n-provider";

vi.mock("react-native", () => vi.importActual("react-native-web"));
vi.mock("@/shared/theme/tokens", () => import("../../../shared/theme/tokens"));
vi.mock("@/shared/theme/theme-provider", () => ({
  useAppTheme: () => ({ colorScheme: "light", palette: { brand: "#3DC8F2", brandTint: "#EAF9FE", action: "#08799C", onBrand: "#102D40", onAction: "#FFFFFF", surface: "#FFFFFF", background: "#F5F9FC", border: "#D8E8EF", text: "#102D40", muted: "#526875", success: "#18794E", warning: "#8A5A00", error: "#B42318" } }),
}));
vi.mock("../data/catalog-api", () => ({}));
vi.mock("./catalog-screen", () => ({ CatalogScreen: () => null }));

it("renders the curriculum editor without raw text in a View when no error is present", async () => {
  const { renderToStaticMarkup } = await vi.importActual<{
    renderToStaticMarkup: (element: ReactElement) => string;
  }>("react-dom/server");
  const consoleError = vi.spyOn(console, "error").mockImplementation(() => {});
  try {
    expect(renderToStaticMarkup(<I18nProvider><AcademicSetup /></I18nProvider>)).toContain("Curriculum editor");
    expect(consoleError.mock.calls.flat()).not.toContainEqual(
      expect.stringContaining("Unexpected text node:"),
    );
  } finally {
    consoleError.mockRestore();
  }
});
