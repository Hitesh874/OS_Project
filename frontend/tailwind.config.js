/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        dark: {
          900: "#0B0F19",
          800: "#111827",
          700: "#1F2937",
          600: "#374151"
        },
        cyber: {
          blue: "#38BDF8",
          purple: "#A855F7",
          emerald: "#10B981",
          rose: "#F43F5E",
          amber: "#F59E0B"
        }
      }
    },
  },
  plugins: [],
}

