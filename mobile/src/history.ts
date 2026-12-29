import AsyncStorage from "@react-native-async-storage/async-storage";

import type { IdentifyResult } from "./api";

const KEY = "echoframe.history.v1";
const LIMIT = 30;

export interface HistoryItem {
  id: string;
  date: string;
  label: string;
  detail: string;
}

export async function loadHistory(): Promise<HistoryItem[]> {
  try {
    const raw = await AsyncStorage.getItem(KEY);
    const items: unknown = raw ? JSON.parse(raw) : [];
    return Array.isArray(items) ? (items as HistoryItem[]) : [];
  } catch {
    return []; // un historique abîmé ne doit pas bloquer l'application
  }
}

export async function addToHistory(items: HistoryItem[], result: IdentifyResult): Promise<HistoryItem[]> {
  const found = [result.music, result.video].filter((m) => m !== null);
  if (found.length === 0) return items;
  const now = new Date();
  const item: HistoryItem = {
    id: String(now.getTime()),
    date: now.toISOString(),
    label: found.map((m) => m.title).join(" + "),
    detail: result.music && result.video ? "Musique et vidéo" : result.music ? "Musique" : "Vidéo",
  };
  const next = [item, ...items].slice(0, LIMIT);
  await AsyncStorage.setItem(KEY, JSON.stringify(next)).catch(() => undefined);
  return next;
}

export async function clearHistory(): Promise<HistoryItem[]> {
  await AsyncStorage.removeItem(KEY).catch(() => undefined);
  return [];
}
