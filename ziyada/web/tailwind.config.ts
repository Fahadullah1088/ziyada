import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: "#0B1F3A",
        ink: "#1D2939",
        mute: "#667085",
        line: "#E4E7EC",
        paper: "#F6F7F9",
        signal: "#00A86B",
        "signal-text": "#007A4D",
        "signal-tint": "#E6F6EF",
        amber: "#F5A524",
        "amber-text": "#8A5A00",
        "amber-tint": "#FEF4E1",
        alert: "#E5484D",
        "alert-text": "#B42318",
        "alert-tint": "#FDECEC",
        demo: "#6941C6",
      },
      fontFamily: {
        sans: ["var(--font-plex)", "IBM Plex Sans Arabic", "sans-serif"],
      },
      boxShadow: {
        bar: "0 8px 24px rgba(11, 31, 58, 0.08)",
      },
    },
  },
  plugins: [],
};

export default config;
