import { useWindowDimensions } from "react-native";

import { breakpoint } from "./tokens";

export function useResponsive() {
  const { width } = useWindowDimensions();
  return {
    width,
    isMobile: width < breakpoint.tablet,
    isTablet: width >= breakpoint.tablet && width < breakpoint.desktop,
    isDesktop: width >= breakpoint.desktop,
  };
}
