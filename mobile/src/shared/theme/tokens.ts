export const color = {
  brand: "#0C2B47",
  brandTint: "#E7F1FA",
  action: "#155FA0",
  onBrand: "#FFFFFF",
  onBrandTint: "#176B62",
  onAction: "#FFFFFF",
  surface: "#FFFFFF",
  background: "#F3F6FA",
  border: "#DCE4EE",
  text: "#132235",
  muted: "#64748B",
  success: "#157F63",
  warning: "#855D08",
  error: "#B93C46",
} as const;

export const darkColor = {
  ...color,
  brand: "#95B7D5",
  brandTint: "#1C3550",
  onBrand: "#071827",
  onBrandTint: "#B8D2E8",
  surface: "#14283C",
  background: "#0A1D30",
  border: "#30465A",
  text: "#EDF4FA",
  muted: "#A8B9C9",
  action: "#4C98D4",
  onAction: "#FFFFFF",
  success: "#53B999",
  warning: "#EAB308",
  error: "#F17A83",
} as const;

export type Palette = { [Key in keyof typeof color]: string };

export const spacing = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32 } as const;
export const breakpoint = { tablet: 600, desktop: 1024 } as const;
export const touchTarget = 44;
