/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
        mono: ["JetBrains Mono", "Consolas", "monospace"],
      },
      colors: {
        imcs: {
          bg: "#F5F7F0",
          card: "#FFFFFF",
          green: "#648568",
          "green-hover": "#537057",
          "green-soft": "#EAF0EA",
          dark: "#26352B",
          muted: "#718078",
          border: "#DCE3D8",
        },
      },
    },
  },
  plugins: [],
};
