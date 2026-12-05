import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        canvas: "var(--canvas)",
        surface: "var(--surface)",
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
        },
      },
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
        serif: ["var(--font-serif)", "Georgia", "serif"],
      },
      borderRadius: {
        chip: "4px",
        control: "8px",
        card: "12px",
        phone: "28px",
      },
      boxShadow: {
        float: "0 1px 2px rgba(28, 38, 33, 0.06), 0 12px 32px -8px rgba(28, 38, 33, 0.18)",
      },
    },
  },
  plugins: [],
};

export default config;
