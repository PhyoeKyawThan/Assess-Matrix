export const color = {
  brand: "#176B62",
  brandTint: "#D9EEE8",
  action: "#176B62",
  onBrand: "#FFFFFF",
  onBrandTint: "#176B62",
  onAction: "#FFFFFF",
  surface: "#FFFEFA",
  background: "#F5F4EF",
  border: "#E3E4DC",
  text: "#1C2C2A",
  muted: "#606E68",
  success: "#326846",
  warning: "#806632",
  error: "#98463D",
} as const;

export const darkColor = {
  ...color,
  brand: "#80C6B5",
  brandTint: "#24453E",
  onBrand: "#10231F",
  onBrandTint: "#B7E1D4",
  surface: "#1A2724",
  background: "#111A18",
  border: "#34423D",
  text: "#F2F3ED",
  muted: "#B4BEB8",
  action: "#80C6B5",
  onAction: "#10231F",
  success: "#9BD2AA",
  warning: "#E5C97A",
  error: "#E5A299",
} as const;

export type Palette = { [Key in keyof typeof color]: string };

export const spacing = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32 } as const;
export const breakpoint = { tablet: 600, desktop: 1024 } as const;
export const touchTarget = 44;
