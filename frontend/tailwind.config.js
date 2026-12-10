/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        // MASS IDE dark theme — inspired by the product logo
        base: "#0D0F14", // app background
        deeper: "#0A0C12", // terminal / gutter / code wells
        surface: "#171A21", // panels, cards, header
        elevated: "#252A34", // hover surfaces, chips, buttons
        line: "#303541", // borders, dividers
        accent: "#4169E1", // primary action / active / focus
        accenthover: "#5279F0",
        ink: "#F5F7FA", // primary text
        secondary: "#A1A1AA",
        muted: "#858B98",
        success: "#22C55E",
        warning: "#FFB52E",
        danger: "#FF4545",
        // legacy alias kept for compatibility
        mass: { 500: "#4169E1", 600: "#4169E1", 700: "#5279F0" },
      },
      fontFamily: {
        sans: [
          "Inter",
          "ui-sans-serif",
          "system-ui",
          "-apple-system",
          "Segoe UI",
          "Roboto",
          "sans-serif",
        ],
        mono: [
          "ui-monospace",
          "SFMono-Regular",
          "Menlo",
          "Monaco",
          "Consolas",
          "Liberation Mono",
          "monospace",
        ],
      },
    },
  },
  plugins: [],
};
