import { Platform, Pressable } from "react-native";
import { useI18n } from "@/shared/i18n/i18n-provider";

import type { Palette } from "@/shared/theme/tokens";

import { Icon, type IconName } from "./icon";

export function IconButton({ name, label, onPress, palette, disabled = false, danger = false }: {
  name: IconName; label: string; onPress: () => void; palette: Palette; disabled?: boolean; danger?: boolean;
}) {
  const { t } = useI18n();
  const translatedLabel = t(label);
  if (Platform.OS === "web") return <button type="button" className={`am-icon-button${danger ? " am-danger" : ""}`}
    aria-label={translatedLabel} title={translatedLabel} disabled={disabled} onClick={onPress}
    style={{ color: danger ? palette.error : palette.action }}><Icon name={name} color="currentColor" /></button>;
  return <Pressable accessibilityRole="button" accessibilityLabel={translatedLabel} accessibilityState={{ disabled }}
    disabled={disabled} onPress={onPress} style={{ width: 44, height: 44, justifyContent: "center", alignItems: "center",
      borderWidth: 1, borderColor: danger ? palette.error : palette.border, borderRadius: 11, opacity: disabled ? 0.5 : 1 }}>
    <Icon name={name} color={danger ? palette.error : palette.action} />
  </Pressable>;
}

export function InlineIconLabel({ name, children, palette }: {
  name: IconName; children: string; palette: Palette;
}) {
  return <span className="am-inline-icon-label"><Icon name={name} color={palette.muted} size={16} />{children}</span>;
}
