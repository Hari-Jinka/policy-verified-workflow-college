/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#effaf8", 100: "#d7efe9", 200: "#b0e0d6", 300: "#7ccbbd", 400: "#4bb0a2",
          500: "#2a958a", 600: "#14867d", 700: "#106b64", 800: "#0f554f", 900: "#0d4642",
        },
      },
      fontFamily: { sans: ["Inter", "ui-sans-serif", "system-ui", "Segoe UI", "Roboto", "sans-serif"] },
      boxShadow: { card: "0 1px 2px rgba(16,24,40,.05), 0 1px 3px rgba(16,24,40,.06)" },
    },
  },
  plugins: [],
};
