/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        forest: {
          950: "#10291F"
        },
        harvest: {
          500: "#45A56B"
        },
        gold: {
          500: "#D6A84B"
        },
        canvas: "var(--bg-canvas)",
        surface: "var(--bg-surface)",
        "surface-elevated": "var(--bg-surface-elevated)",
        subtle: "var(--bg-subtle)",
        "border-subtle": "var(--border-subtle)",
        "ink-primary": "var(--text-primary)",
        "ink-secondary": "var(--text-secondary)",
        brand: {
          primary: "var(--brand-primary)",
          "primary-fg": "var(--brand-primary-fg)",
          accent: "var(--brand-accent)",
          "accent-fg": "var(--brand-accent-fg)"
        },
        status: {
          healthy: "var(--status-healthy)",
          warning: "var(--status-warning)",
          danger: "var(--status-danger)",
          info: "var(--status-info)",
          simulated: "var(--status-simulated)"
        },
        sidebar: {
          bg: "var(--sidebar-bg)",
          text: "var(--sidebar-text)",
          muted: "var(--sidebar-muted)",
          border: "var(--sidebar-border)"
        }
      },
      fontFamily: {
        sans: ["var(--font-sans)"],
        display: ["var(--font-display)"],
        mono: ["var(--font-mono)"]
      },
      borderRadius: {
        input: "6px",
        card: "10px",
        modal: "14px"
      }
    }
  }
};
