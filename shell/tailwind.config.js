/** @type {import('tailwindcss').Config} */
const shades = ["50", "100", "200", "300", "400", "500", "600", "700", "800", "900", "950"];

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // neutral / amber / red 由 index.css 的 CSS 变量提供（两套主题各一组）；
        // sky / emerald 这类点缀保持 Tailwind 原值。
        neutral: Object.fromEntries(
          shades.map((shade) => [shade, `rgb(var(--n-${shade}) / <alpha-value>)`]),
        ),
        amber: Object.fromEntries(
          shades.map((shade) => [shade, `rgb(var(--a-${shade}) / <alpha-value>)`]),
        ),
        red: Object.fromEntries(
          shades.map((shade) => [shade, `rgb(var(--r-${shade}) / <alpha-value>)`]),
        ),
      },
    },
  },
  plugins: [],
};
