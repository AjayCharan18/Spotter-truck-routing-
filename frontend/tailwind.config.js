/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["IBM Plex Sans", "Segoe UI", "sans-serif"],
        mono: ["IBM Plex Mono", "ui-monospace", "monospace"],
      },
      colors: {
        ink: {
          950: "#070b14",
          900: "#0c1322",
          800: "#121b2e",
          700: "#1b2740",
        },
      },
      boxShadow: {
        panel: "0 18px 50px rgba(0,0,0,0.35)",
      },
    },
  },
  plugins: [],
};
