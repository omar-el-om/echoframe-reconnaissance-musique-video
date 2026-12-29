import { useColorScheme } from "react-native";

const light = {
  bg: "#f3f5f2", surface: "#ffffff", ink: "#17211c", muted: "#5a6a61",
  accent: "#0b6e4f", accentInk: "#ffffff", line: "#d5ddd7", video: "#8a4b08", error: "#b3261e",
};
const dark: Theme = {
  bg: "#101613", surface: "#1a231e", ink: "#e8efea", muted: "#9db0a5",
  accent: "#5fd3a6", accentInk: "#08261b", line: "#2d3a33", video: "#f0b060", error: "#ffb4ab",
};

export type Theme = typeof light;
export const useTheme = (): Theme => (useColorScheme() === "dark" ? dark : light);
