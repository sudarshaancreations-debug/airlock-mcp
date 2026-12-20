import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        daylight: "#F5F6F8",
        frostedWell: "#EEF0F4",
        amberGold: "#B47B1B",
        mutedSilver: "#64748B",
        matteCrimson: "#C83A32",
      },
      fontFamily: {
        sans: [
          "SF Pro Display",
          "-apple-system",
          "BlinkMacSystemFont",
          "Inter",
          "sans-serif",
        ],
        mono: [
          "SF Mono",
          "ui-monospace",
          "SFMono-Regular",
          "Menlo",
          "monospace",
        ],
      },
      backdropBlur: {
        "3xl": "48px",
      },
    },
  },
  plugins: [],
};

export default config;
