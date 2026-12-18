import { cloneElement, isValidElement, type ComponentProps, type ReactNode } from "react";
import { Platform, Text as NativeText, TextInput as NativeTextInput } from "react-native";

import { useAppTheme } from "@/shared/theme/theme-provider";
import { spacing } from "@/shared/theme/tokens";

import { useI18n } from "./i18n-provider";

function translateChildren(children: ReactNode, translate: (key: string) => string): ReactNode {
  if (typeof children === "string") return translate(children);
  if (Array.isArray(children)) return children.map((child) => translateChildren(child, translate));
  if (isValidElement<{ children?: ReactNode }>(children) && children.props.children !== undefined) {
    return cloneElement(children, {}, translateChildren(children.props.children, translate));
  }
  return children;
}

export function Text(props: ComponentProps<typeof NativeText>) {
  const { t } = useI18n();
  const { palette } = useAppTheme();
  return <NativeText {...props} style={[{ color: palette.text }, props.style]}
    accessibilityLabel={props.accessibilityLabel ? t(props.accessibilityLabel) : undefined}>
    {translateChildren(props.children, (value) => t(value))}
  </NativeText>;
}

export function TextInput(props: ComponentProps<typeof NativeTextInput>) {
  const { t } = useI18n();
  const { palette } = useAppTheme();
  return <NativeTextInput {...props}
    style={[{
      width: "100%",
      minWidth: 0,
      minHeight: 46,
      borderWidth: 1,
      borderColor: palette.border,
      borderRadius: 10,
      paddingHorizontal: spacing.md,
      paddingVertical: spacing.sm,
      color: palette.text,
      backgroundColor: palette.surface,
      fontSize: 16,
    }, props.style]}
    placeholderTextColor={props.placeholderTextColor ?? palette.muted}
    placeholder={props.placeholder ? t(props.placeholder) : undefined}
    aria-label={props["aria-label"] ? t(props["aria-label"]) : undefined}
    accessibilityLabel={props.accessibilityLabel ? t(props.accessibilityLabel) : undefined} />;
}

export function LocaleText({ children }: { children: string }) {
  const { t } = useI18n();
  return Platform.OS === "web" ? t(children) : <NativeText>{t(children)}</NativeText>;
}

export function LocalizedInput(props: ComponentProps<"input">) {
  const { t } = useI18n();
  return <input {...props}
    placeholder={props.placeholder ? t(props.placeholder) : undefined}
    aria-label={props["aria-label"] ? t(props["aria-label"]) : undefined}
    title={props.title ? t(props.title) : undefined} />;
}

export function LocalizedTextarea(props: ComponentProps<"textarea">) {
  const { t } = useI18n();
  return <textarea {...props}
    placeholder={props.placeholder ? t(props.placeholder) : undefined}
    aria-label={props["aria-label"] ? t(props["aria-label"]) : undefined}
    title={props.title ? t(props.title) : undefined} />;
}
