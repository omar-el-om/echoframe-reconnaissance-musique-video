import { RecordingPresets, requestRecordingPermissionsAsync, setAudioModeAsync, useAudioRecorder } from "expo-audio";
import * as ImagePicker from "expo-image-picker";
import { StatusBar } from "expo-status-bar";
import { useEffect, useState } from "react";
import { Platform, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { SafeAreaProvider, SafeAreaView } from "react-native-safe-area-context";

import { identify, type Clip, type IdentifyResult } from "./src/api";
import { addToHistory, clearHistory, loadHistory, type HistoryItem } from "./src/history";
import { ListenButton } from "./src/ListenButton";
import { MatchCard } from "./src/MatchCard";
import { useTheme } from "./src/theme";

const RECORD_SECONDS = 8;
const VIDEO_SECONDS = 10;

type Phase =
  | { name: "idle" }
  | { name: "listening"; left: number }
  | { name: "searching"; progress: number }
  | { name: "error"; message: string }
  | { name: "result"; result: IdentifyResult };

const wait = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

export default function App() {
  return (
    <SafeAreaProvider>
      <Home />
    </SafeAreaProvider>
  );
}

function Home() {
  const theme = useTheme();
  const recorder = useAudioRecorder(RecordingPresets.HIGH_QUALITY);
  const [phase, setPhase] = useState<Phase>({ name: "idle" });
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const busy = phase.name === "listening" || phase.name === "searching";

  useEffect(() => {
    void loadHistory().then(setHistory);
  }, []);

  /** Toute erreur finit à l'écran avec un message, jamais dans le vide. */
  async function guard(action: () => Promise<void>) {
    try {
      await action();
    } catch (error) {
      setPhase({ name: "error", message: error instanceof Error ? error.message : "Erreur inattendue." });
    }
  }

  async function search(clip: Clip) {
    setPhase({ name: "searching", progress: 0 });
    const result = await identify(clip, (progress) => setPhase({ name: "searching", progress }));
    setPhase({ name: "result", result });
    setHistory(await addToHistory(history, result));
  }

  async function listen() {
    const permission = await requestRecordingPermissionsAsync();
    if (!permission.granted) throw new Error("Autorise le micro dans les réglages pour écouter.");
    await setAudioModeAsync({ allowsRecording: true, playsInSilentMode: true });
    await recorder.prepareToRecordAsync();
    recorder.record();
    for (let left = RECORD_SECONDS; left > 0; left--) {
      setPhase({ name: "listening", left });
      await wait(1000);
    }
    await recorder.stop();
    await setAudioModeAsync({ allowsRecording: false });
    if (!recorder.uri) throw new Error("L'enregistrement est vide.");
    await search({ uri: recorder.uri, name: "micro.m4a", type: "audio/mp4" });
  }

  async function pickVideo(source: "camera" | "library") {
    if (source === "camera") {
      const permission = await ImagePicker.requestCameraPermissionsAsync();
      if (!permission.granted) throw new Error("Autorise la caméra dans les réglages pour filmer.");
    }
    const open = source === "camera" ? ImagePicker.launchCameraAsync : ImagePicker.launchImageLibraryAsync;
    const picked = await open({ mediaTypes: ["videos"], videoMaxDuration: VIDEO_SECONDS });
    const asset = picked.canceled ? undefined : picked.assets[0];
    if (asset) {
      await search({ uri: asset.uri, name: asset.fileName ?? "video.mp4", type: asset.mimeType ?? "video/mp4" });
    }
  }

  const status =
    phase.name === "listening" ? { label: "J'écoute…", hint: `encore ${phase.left} s` }
    : phase.name === "searching" ? {
        label: "Recherche…",
        hint: phase.progress < 1 ? `envoi ${Math.round(phase.progress * 100)} %` : "comparaison",
      }
    : { label: "Écouter", hint: "reconnaître une musique" };

  return (
    <SafeAreaView style={[styles.screen, { backgroundColor: theme.bg }]}>
      <StatusBar style="auto" />
      <ScrollView contentContainerStyle={styles.content}>
        <Text accessibilityRole="header" style={[styles.title, { color: theme.ink }]}>EchoFrame</Text>

        <ListenButton theme={theme} {...status} active={busy} disabled={busy} onPress={() => void guard(listen)} />

        <View style={styles.actions}>
          {Platform.OS !== "web" && (
            <Action label="Filmer un écran" disabled={busy} onPress={() => void guard(() => pickVideo("camera"))} />
          )}
          <Action label="Choisir une vidéo" disabled={busy} onPress={() => void guard(() => pickVideo("library"))} />
        </View>

        <View accessibilityLiveRegion="polite" style={styles.results}>
          {phase.name === "error" && (
            <Text style={[styles.message, { color: theme.error }]}>{phase.message}</Text>
          )}
          {phase.name === "result" && !phase.result.matched && (
            <Text style={[styles.message, { color: theme.ink }]}>
              Aucune correspondance. Essaie un extrait plus long ou plus net.
            </Text>
          )}
          {phase.name === "result" && phase.result.music && (
            <MatchCard match={phase.result.music} kind="music" theme={theme} />
          )}
          {phase.name === "result" && phase.result.video && (
            <MatchCard match={phase.result.video} kind="video" theme={theme} />
          )}
        </View>

        {history.length > 0 && (
          <View>
            <View style={styles.row}>
              <Text accessibilityRole="header" style={[styles.subtitle, { color: theme.ink }]}>Historique</Text>
              <Pressable accessibilityRole="button" hitSlop={10} onPress={() => void clearHistory().then(setHistory)}>
                <Text style={{ color: theme.accent }}>Effacer</Text>
              </Pressable>
            </View>
            {history.map((item) => (
              <View key={item.id} style={[styles.item, { borderColor: theme.line }]}>
                <Text style={{ color: theme.ink }}>{item.label}</Text>
                <Text style={{ color: theme.muted }}>
                  {item.detail}, {new Date(item.date).toLocaleDateString("fr-FR")}
                </Text>
              </View>
            ))}
          </View>
        )}
      </ScrollView>
    </SafeAreaView>
  );
}

function Action({ label, disabled, onPress }: { label: string; disabled: boolean; onPress: () => void }) {
  const theme = useTheme();
  return (
    <Pressable
      accessibilityRole="button"
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.action,
        { borderColor: theme.line, backgroundColor: theme.surface, opacity: pressed || disabled ? 0.6 : 1 },
      ]}
    >
      <Text style={[styles.actionLabel, { color: theme.ink }]}>{label}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1 },
  content: { padding: 24, gap: 28, width: "100%", maxWidth: 560, alignSelf: "center" },
  title: { fontSize: 30, fontWeight: "700" },
  subtitle: { fontSize: 18, fontWeight: "600" },
  actions: { flexDirection: "row", gap: 12, justifyContent: "center", flexWrap: "wrap" },
  action: { borderWidth: 1, borderRadius: 12, paddingVertical: 14, paddingHorizontal: 18 },
  actionLabel: { fontSize: 16, fontWeight: "600" },
  results: { gap: 14 },
  message: { fontSize: 16, textAlign: "center" },
  row: { flexDirection: "row", justifyContent: "space-between", alignItems: "baseline" },
  item: { borderBottomWidth: 1, paddingVertical: 12, gap: 2 },
});
