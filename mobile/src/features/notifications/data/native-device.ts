import { AndroidImportance, getDevicePushTokenAsync, getPermissionsAsync, requestPermissionsAsync, setNotificationChannelAsync } from "expo-notifications";
import { deleteItemAsync, getItemAsync, setItemAsync } from "expo-secure-store";
import { Platform } from "react-native";

import { registerDevice, removeDevice } from "./inbox-api";

const key = "assess_matrix_push_device";

export async function enablePush() {
  if (Platform.OS !== "android") return;
  await setNotificationChannelAsync("assessment-updates", { name: "Assessment updates", importance: AndroidImportance.DEFAULT });
  const existing = await getPermissionsAsync();
  const permission = existing.granted ? existing : await requestPermissionsAsync();
  if (!permission.granted) throw new Error("Allow notifications on this device to enable Android push.");
  const token = await getDevicePushTokenAsync();
  if (typeof token.data !== "string" || !token.data) throw new Error("The device did not return an FCM token.");
  const receipt = await registerDevice(token.data);
  const previous = await getItemAsync(key);
  await setItemAsync(key, receipt.id);
  if (previous && previous !== receipt.id) await removeDevice(previous);
}

export async function unregisterPush() {
  if (Platform.OS !== "android") return;
  const device = await getItemAsync(key);
  if (!device) return;
  await removeDevice(device);
  await deleteItemAsync(key);
}
