import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        sage: {
          100: "#E7F5DC",
          200: "#CFE1B9",
          300: "#B6C99B",
          400: "#98A77C",
          500: "#88976C",
          600: "#728156",
          800: "#2B361F",
          900: "#1D2416",
          950: "#13180E",
        },
      },
    },
  },
  plugins: [],
};

export default config;
