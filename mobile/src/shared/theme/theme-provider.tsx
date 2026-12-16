import AsyncStorage from "@react-native-async-storage/async-storage";
import { createContext, useContext, useEffect, useMemo, useState, type PropsWithChildren } from "react";
import { useColorScheme } from "react-native";

import { color, darkColor, type Palette } from "./tokens";

export type ThemeMode = "system" | "light" | "dark";
type ColorScheme = "light" | "dark";
type ThemeContextValue = {
  mode: ThemeMode;
  colorScheme: ColorScheme;
  palette: Palette;
  setMode: (mode: ThemeMode) => void;
};
const STORAGE_KEY = "assess-matrix.theme-mode.v1";
const fallback: ThemeContextValue = {
  mode: "system", colorScheme: "light", palette: color, setMode: () => undefined,
};
const ThemeContext = createContext(fallback);

export function ThemeProvider({ children }: PropsWithChildren) {
  const systemScheme = useColorScheme();
  const [mode, setMode] = useState<ThemeMode>("system");
  const [loaded, setLoaded] = useState(false);
  const colorScheme: ColorScheme = mode === "system" ? systemScheme === "dark" ? "dark" : "light" : mode;
  const palette = colorScheme === "dark" ? darkColor : color;

  useEffect(() => {
    let mounted = true;
    void AsyncStorage.getItem(STORAGE_KEY).then((saved) => {
      if (mounted && (saved === "system" || saved === "light" || saved === "dark")) setMode(saved);
    }).catch(() => undefined).finally(() => {
      if (mounted) setLoaded(true);
    });
    return () => { mounted = false; };
  }, []);

  useEffect(() => {
    if (loaded) void AsyncStorage.setItem(STORAGE_KEY, mode).catch(() => undefined);
    if (typeof document !== "undefined") {
      document.documentElement.dataset.theme = colorScheme;
      document.documentElement.style.colorScheme = colorScheme;
    }
  }, [colorScheme, loaded, mode]);

  const value = useMemo(() => ({ mode, colorScheme, palette, setMode }), [mode, colorScheme, palette]);
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useAppTheme(): ThemeContextValue {
  return useContext(ThemeContext);
}
