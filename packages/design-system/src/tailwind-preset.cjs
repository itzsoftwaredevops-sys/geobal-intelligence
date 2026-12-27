/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        canopy: {
          950: "#051916"
        },
        forest: {
          950: "#051916",
          900: "#10382F"
        },
        teal: {
          700: "#285F64"
        },
        leaf: {
          500: "#518F66"
        },
        mint: {
          200: "#B4E9C4"
        },
        paper: {
          warm: "#F1F4EC"
        },
        harvest: {
          500: "#518F66"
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
        editorial: ["var(--font-editorial)"],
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
