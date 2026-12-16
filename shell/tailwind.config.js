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
        // 语义角色：过程行、正文与新控件只认这一层，两主题换值不换名。
        surface: "rgb(var(--surface) / <alpha-value>)",
        "surface-raised": "rgb(var(--surface-raised) / <alpha-value>)",
        "surface-hover": "rgb(var(--surface-hover) / <alpha-value>)",
        line: "rgb(var(--line) / <alpha-value>)",
        "line-strong": "rgb(var(--line-strong) / <alpha-value>)",
        fg: "rgb(var(--fg) / <alpha-value>)",
        "fg-secondary": "rgb(var(--fg-secondary) / <alpha-value>)",
        "fg-muted": "rgb(var(--fg-muted) / <alpha-value>)",
        // 原型 token 层（docs/prototype/tokens.css）：侧栏、三层表面、气泡与四档文字。
        "bg-base": "rgb(var(--bg-base) / <alpha-value>)",
        "bg-sidebar": "rgb(var(--bg-sidebar) / <alpha-value>)",
        "layer-1": "rgb(var(--layer-1) / <alpha-value>)",
        "layer-2": "rgb(var(--layer-2) / <alpha-value>)",
        "layer-3": "rgb(var(--layer-3) / <alpha-value>)",
        bubble: "rgb(var(--bubble) / <alpha-value>)",
        "label-primary": "rgb(var(--label-primary) / <alpha-value>)",
        "label-secondary": "rgb(var(--label-secondary) / <alpha-value>)",
        "label-tertiary": "rgb(var(--label-tertiary) / <alpha-value>)",
        "label-caption": "rgb(var(--label-caption) / <alpha-value>)",
        success: "rgb(var(--success) / <alpha-value>)",
        warn: "rgb(var(--warn) / <alpha-value>)",
        error: "rgb(var(--error) / <alpha-value>)",
        done: "rgb(var(--done) / <alpha-value>)",
        // DSH 审计 token 表（2026-12-16）：主行动蓝与第四档文字。值在 index.css 两个
        // 主题块里成对出现；本轮只入层，不接消费点（主按钮仍用 bg-fg）。
        "action-fill": "rgb(var(--action-fill) / <alpha-value>)",
        "action-hover": "rgb(var(--action-hover) / <alpha-value>)",
        "fg-caption": "rgb(var(--fg-caption) / <alpha-value>)",
      },
      fontFamily: {
        sans: ["var(--font-sans)"],
      },
      // 非颜色 token（值在 index.css 的「非颜色 token 层」里）：字号只给 font-size，
      // 行高单独走 leading-code，避免像 text-[13px] 那样意外带上 line-height。
      fontSize: {
        10: "var(--text-10)",
        11: "var(--text-11)",
        13: "var(--text-13)",
        body: ["14px", "24px"],
        code: "var(--text-code)",
      },
      lineHeight: {
        code: "var(--leading-code)",
      },
      borderRadius: {
        panel: "var(--radius-panel)",
        pill: "var(--radius-pill)",
      },
      boxShadow: {
        float: "var(--shadow-float)",
        panel: "var(--shadow-panel)",
        modal: "var(--shadow-modal)",
        soft: "var(--elevation-soft)",
        prominent: "var(--elevation-prominent)",
        lv2: "var(--shadow-lv2)",
      },
      zIndex: {
        local: "var(--z-local)",
        popover: "var(--z-popover)",
        scrim: "var(--z-scrim)",
        drawer: "var(--z-drawer)",
        panel: "var(--z-panel)",
        dialog: "var(--z-dialog)",
      },
      transitionDuration: {
        fast: "var(--motion-fast)",
      },
      width: {
        dialog: "var(--width-dialog)",
      },
      maxHeight: {
        overlay: "var(--max-h-overlay)",
      },
    },
  },
  plugins: [],
};
