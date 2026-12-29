import { useEffect, useRef } from "react";
import { Animated, Easing, Pressable, StyleSheet, Text } from "react-native";

import type { Theme } from "./theme";

interface Props {
  theme: Theme;
  label: string;
  hint: string;
  active: boolean;
  disabled: boolean;
  onPress: () => void;
}

export function ListenButton({ theme, label, hint, active, disabled, onPress }: Props) {
  const pulse = useRef(new Animated.Value(0)).current;

  useEffect(() => {
    if (!active) {
      pulse.setValue(0);
      return;
    }
    const half = (toValue: number) =>
      Animated.timing(pulse, { toValue, duration: 700, easing: Easing.inOut(Easing.quad), useNativeDriver: true });
    const loop = Animated.loop(Animated.sequence([half(1), half(0)]));
    loop.start();
    return () => loop.stop();
  }, [active, pulse]);

  const scale = pulse.interpolate({ inputRange: [0, 1], outputRange: [1, 1.06] });
  return (
    <Animated.View style={[styles.wrap, { transform: [{ scale }] }]}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={label}
        accessibilityState={{ disabled, busy: active }}
        disabled={disabled}
        onPress={onPress}
        style={({ pressed }) => [
          styles.button,
          { backgroundColor: theme.accent, opacity: pressed || (disabled && !active) ? 0.7 : 1 },
        ]}
      >
        <Text style={[styles.label, { color: theme.accentInk }]}>{label}</Text>
        <Text style={[styles.hint, { color: theme.accentInk }]}>{hint}</Text>
      </Pressable>
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  wrap: { alignSelf: "center" },
  button: { width: 220, height: 220, borderRadius: 110, alignItems: "center", justifyContent: "center", gap: 4 },
  label: { fontSize: 26, fontWeight: "700" },
  hint: { fontSize: 15 },
});
