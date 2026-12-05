import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        canvas: "var(--canvas)",
        surface: { DEFAULT: "var(--surface)", 2: "var(--surface-2)" },
        paper: "var(--paper)",
        neg: "var(--neg)",
        onaccent: "var(--on-accent)",
        ink: {
          DEFAULT: "var(--ink)",
          2: "var(--ink-2)",
          3: "var(--ink-3)",
        },
        line: {
          DEFAULT: "var(--line)",
          strong: "var(--line-strong)",
        },
        accent: {
          DEFAULT: "var(--accent)",
          strong: "var(--accent-strong)",
        },
        out: { DEFAULT: "var(--out)", soft: "var(--out-soft)" },
        fresh: "var(--fresh)",
        wash: "var(--wash)",
        chat: {
          wall: "var(--chat-wall)",
          mine: "var(--chat-mine)",
          theirs: "var(--chat-theirs)",
          bar: "var(--chat-bar)",
          send: "var(--chat-send)",
        },
      },
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
        display: ["var(--font-sans)", "system-ui", "sans-serif"],
        rounded: ["var(--font-sans)", "system-ui", "sans-serif"],
      },
      borderRadius: {
        chip: "8px",
        control: "12px",
        card: "22px",
        phone: "38px",
      },
      boxShadow: {
        float: "0 24px 60px -24px rgba(22, 20, 15, 0.35)",
      },
    },
  },
  plugins: [],
};

export default config;
