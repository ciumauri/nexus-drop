import type { Config } from "tailwindcss";
import plugin from "tailwindcss/plugin";
import tailwindcssAnimate from "tailwindcss-animate";

/** Variantes data-* usadas pelos componentes Shadcn (base-ui), sem importar shadcn/dist/tailwind.css */
const shadcnDataVariants = plugin(({ addVariant, addUtilities }) => {
  addVariant(
    "data-open",
    '&:is([data-state="open"],[data-open]:not([data-open="false"]))'
  );
  addVariant(
    "data-closed",
    '&:is([data-state="closed"],[data-closed]:not([data-closed="false"]))'
  );
  addVariant(
    "data-checked",
    '&:is([data-state="checked"],[data-checked]:not([data-checked="false"]))'
  );
  addVariant(
    "data-unchecked",
    '&:is([data-state="unchecked"],[data-unchecked]:not([data-unchecked="false"]))'
  );
  addVariant("data-selected", '&:is([data-selected="true"])');
  addVariant(
    "data-disabled",
    '&:is([data-disabled="true"],[data-disabled]:not([data-disabled="false"]))'
  );
  addVariant(
    "data-active",
    '&:is([data-state="active"],[data-active]:not([data-active="false"]))'
  );
  addVariant("data-horizontal", '&[data-orientation="horizontal"]');
  addVariant("data-vertical", '&[data-orientation="vertical"]');
  addUtilities({
    ".no-scrollbar": {
      "-ms-overflow-style": "none",
      "scrollbar-width": "none",
      "&::-webkit-scrollbar": { display: "none" },
    },
  });
});

const config: Config = {
  darkMode: ["class"],
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        border: "var(--border)",
        input: "var(--input)",
        ring: "var(--ring)",
        background: "var(--background)",
        foreground: "var(--foreground)",
        primary: {
          DEFAULT: "var(--primary)",
          foreground: "var(--primary-foreground)",
        },
        secondary: {
          DEFAULT: "var(--secondary)",
          foreground: "var(--secondary-foreground)",
        },
        destructive: {
          DEFAULT: "var(--destructive)",
          foreground: "var(--destructive-foreground)",
        },
        muted: {
          DEFAULT: "var(--muted)",
          foreground: "var(--muted-foreground)",
        },
        accent: {
          DEFAULT: "var(--accent)",
          foreground: "var(--accent-foreground)",
        },
        popover: {
          DEFAULT: "var(--popover)",
          foreground: "var(--popover-foreground)",
        },
        card: {
          DEFAULT: "var(--card)",
          foreground: "var(--card-foreground)",
        },
        chart: {
          1: "var(--chart-1)",
          2: "var(--chart-2)",
          3: "var(--chart-3)",
          4: "var(--chart-4)",
          5: "var(--chart-5)",
        },
        sidebar: {
          DEFAULT: "var(--sidebar)",
          foreground: "var(--sidebar-foreground)",
          primary: "var(--sidebar-primary)",
          "primary-foreground": "var(--sidebar-primary-foreground)",
          accent: "var(--sidebar-accent)",
          "accent-foreground": "var(--sidebar-accent-foreground)",
          border: "var(--sidebar-border)",
          ring: "var(--sidebar-ring)",
        },
      },
      borderRadius: {
        lg: "var(--radius)",
        md: "calc(var(--radius) - 2px)",
        sm: "calc(var(--radius) - 4px)",
      },
      keyframes: {
        "nexus-indeterminate": {
          "0%": { left: "-33%" },
          "100%": { left: "100%" },
        },
      },
      animation: {
        "nexus-indeterminate": "nexus-indeterminate 1.15s ease-in-out infinite",
      },
    },
  },
  plugins: [tailwindcssAnimate, shadcnDataVariants],
};

export default config;
