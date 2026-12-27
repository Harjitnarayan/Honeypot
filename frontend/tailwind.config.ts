import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    colors: {
      transparent: "transparent",
      current: "currentColor",
      ink: "var(--color-ink)",
      navy: "var(--color-navy)",
      royal: "var(--color-royal)",
      lime: "var(--color-lime)",
      white: "var(--color-white)",
      danger: "var(--color-danger)",
    },
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
      backgroundImage: {
        "brand-gradient":
          "linear-gradient(135deg, var(--color-ink) 0%, var(--color-navy) 45%, var(--color-royal) 82%, var(--color-lime) 100%)",
      },
    },
  },
  plugins: [],
} satisfies Config;
