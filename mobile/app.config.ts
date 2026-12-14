import type { ConfigContext, ExpoConfig } from "expo/config";

export default function configure({ config }: ConfigContext): ExpoConfig {
  const googleServicesFile = process.env.FCM_ANDROID_CONFIG;
  return {
    ...config,
    android: { ...config.android, ...(googleServicesFile ? { googleServicesFile } : {}) },
    plugins: [...(config.plugins ?? []), ...(googleServicesFile ? ["expo-notifications"] : [])],
  };
}
