import { Linking, Pressable, StyleSheet, Text, View } from "react-native";

import type { Match } from "./api";
import type { Theme } from "./theme";

const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

export function MatchCard({ match, kind, theme }: { match: Match; kind: "music" | "video"; theme: Theme }) {
  const position = Math.min(99, (100 * match.position_s) / match.duration_s);
  const url = match.source_url;
  return (
    <View style={[styles.card, { backgroundColor: theme.surface, borderColor: theme.line }]}>
      <Text style={[styles.kind, { color: kind === "video" ? theme.video : theme.accent }]}>
        {kind === "video" ? "Vidéo" : "Musique"}
      </Text>
      <Text style={[styles.title, { color: theme.ink }]}>{match.title}</Text>
      {match.author !== "" && <Text style={{ color: theme.ink }}>{match.author}</Text>}
      <View style={[styles.track, { backgroundColor: theme.line }]}>
        <View style={[styles.cursor, { backgroundColor: theme.ink, left: `${position}%` }]} />
      </View>
      <Text style={{ color: theme.muted }}>
        Passage à {clock(match.position_s)} sur {clock(match.duration_s)}, confiance{" "}
        {Math.round(match.confidence * 100)} %
      </Text>
      {url !== null && (
        <Pressable accessibilityRole="link" onPress={() => void Linking.openURL(url)} hitSlop={8}>
          <Text style={[styles.link, { color: theme.accent }]}>Ouvrir la source</Text>
        </Pressable>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  card: { borderWidth: 1, borderRadius: 12, padding: 18, gap: 8 },
  kind: { fontWeight: "600" },
  title: { fontSize: 21, fontWeight: "700" },
  track: { height: 8, borderRadius: 4, marginVertical: 6 },
  cursor: { position: "absolute", top: -4, width: 4, height: 16, borderRadius: 2 },
  link: { fontWeight: "600", textDecorationLine: "underline" },
});
