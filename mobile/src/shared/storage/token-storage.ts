import { Platform } from "react-native";
import * as SecureStore from "expo-secure-store";
import type { Token } from "@/shared/api/generated/types.gen";

const ACCESS = "assess-matrix.access";
const REFRESH = "assess-matrix.refresh";

export type TokenPair = Token;

export async function readTokens(): Promise<TokenPair | null> {
  if (Platform.OS === "web") return null;
  const [access, refresh] = await Promise.all([
    SecureStore.getItemAsync(ACCESS),
    SecureStore.getItemAsync(REFRESH),
  ]);
  return access && refresh ? { access, refresh } : null;
}

export async function writeTokens(tokens: TokenPair): Promise<void> {
  if (Platform.OS === "web") return;
  await Promise.all([
    SecureStore.setItemAsync(ACCESS, tokens.access),
    SecureStore.setItemAsync(REFRESH, tokens.refresh),
  ]);
}

export async function clearTokens(): Promise<void> {
  if (Platform.OS === "web") return;
  await Promise.all([
    SecureStore.deleteItemAsync(ACCESS),
    SecureStore.deleteItemAsync(REFRESH),
  ]);
}
