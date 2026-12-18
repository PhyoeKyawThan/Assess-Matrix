export const color = {
  brand: "#3DC8F2",
  brandTint: "#EAF9FE",
  action: "#08799C",
  onBrand: "#102D40",
  onBrandTint: "#102D40",
  onAction: "#FFFFFF",
  surface: "#FFFFFF",
  background: "#F5F9FC",
  border: "#D8E8EF",
  text: "#102D40",
  muted: "#526875",
  success: "#18794E",
  warning: "#8A5A00",
  error: "#B42318",
} as const;

export const darkColor = {
  ...color,
  brandTint: "#1A3442",
  onBrandTint: "#F2F8FA",
  surface: "#132733",
  background: "#091922",
  border: "#294552",
  text: "#F2F8FA",
  muted: "#B7C9D1",
  action: "#69D7F7",
  onAction: "#102D40",
  success: "#8FE0B5",
  warning: "#FFD27A",
  error: "#FFA69E",
} as const;

export type Palette = { [Key in keyof typeof color]: string };

export const spacing = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32 } as const;
export const breakpoint = { tablet: 600, desktop: 1024 } as const;
export const touchTarget = 44;
