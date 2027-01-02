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
        ink: { 800: "#1b2340", 900: "#111830", 950: "#0b1022" },
      },
      fontFamily: { sans: ["Inter", "ui-sans-serif", "system-ui", "Segoe UI", "Roboto", "sans-serif"] },
      boxShadow: {
        card: "0 1px 2px rgba(16,24,40,.05), 0 4px 14px rgba(16,24,40,.06)",
        lift: "0 10px 30px -8px rgba(20,134,125,.35)",
        glow: "0 0 0 4px rgba(20,134,125,.15)",
      },
      keyframes: {
        "fade-up": { "0%": { opacity: 0, transform: "translateY(10px)" }, "100%": { opacity: 1, transform: "translateY(0)" } },
        "fade-in": { "0%": { opacity: 0 }, "100%": { opacity: 1 } },
        "pop": { "0%": { opacity: 0, transform: "scale(.94)" }, "100%": { opacity: 1, transform: "scale(1)" } },
        "gradient": { "0%,100%": { backgroundPosition: "0% 50%" }, "50%": { backgroundPosition: "100% 50%" } },
        "float": { "0%,100%": { transform: "translateY(0) translateX(0)" }, "50%": { transform: "translateY(-18px) translateX(10px)" } },
        "wave": { "0%,60%,100%": { transform: "rotate(0)" }, "20%": { transform: "rotate(14deg)" }, "40%": { transform: "rotate(-8deg)" } },
      },
      animation: {
        "fade-up": "fade-up .45s ease-out both",
        "fade-in": "fade-in .3s ease-out both",
        "pop": "pop .2s ease-out both",
        "gradient": "gradient 10s ease infinite",
        "float": "float 9s ease-in-out infinite",
        "float-slow": "float 14s ease-in-out infinite",
        "wave": "wave 2.2s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};
