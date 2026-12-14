import type { ReactElement } from "react";
import { expect, it, vi } from "vitest";

import { AcademicSetup } from "./curriculum-editor";

vi.mock("react-native", () => vi.importActual("react-native-web"));
vi.mock("@/shared/theme/tokens", () => import("../../../shared/theme/tokens"));
vi.mock("../data/catalog-api", () => ({}));
vi.mock("./catalog-screen", () => ({ CatalogScreen: () => null }));

it("renders the curriculum editor without raw text in a View when no error is present", async () => {
  const { renderToStaticMarkup } = await vi.importActual<{
    renderToStaticMarkup: (element: ReactElement) => string;
  }>("react-dom/server");
  const consoleError = vi.spyOn(console, "error").mockImplementation(() => {});
  try {
    expect(renderToStaticMarkup(<AcademicSetup />)).toContain("Curriculum editor");
    expect(consoleError.mock.calls.flat()).not.toContainEqual(
      expect.stringContaining("Unexpected text node:"),
    );
  } finally {
    consoleError.mockRestore();
  }
});
