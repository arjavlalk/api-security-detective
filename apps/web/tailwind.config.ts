import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        lyra: {
          950: "#291C0E",
          900: "#352414",
          800: "#6E473B",
          600: "#A78D78",
          400: "#BEB5A9",
          200: "#E1D4C2",
        },
      },
    },
  },
  plugins: [],
};

export default config;
