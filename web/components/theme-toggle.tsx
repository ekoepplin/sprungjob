"use client";

import { useEffect } from "react";
import { THEME_KEY } from "@/lib/theme";

const systemTheme = () =>
  matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";

function apply(theme: string | null) {
  if (theme === "light" || theme === "dark") document.documentElement.dataset.theme = theme;
  else delete document.documentElement.dataset.theme;
}

function toggle() {
  const current = document.documentElement.dataset.theme ?? systemTheme();
  const target = current === "dark" ? "light" : "dark";
  // Back to what the system shows = no override, so later system changes apply again.
  const override = target === systemTheme() ? null : target;
  apply(override);
  try {
    if (override) localStorage.setItem(THEME_KEY, override);
    else localStorage.removeItem(THEME_KEY);
  } catch {
    // Storage blocked: the choice still holds until the next page load.
  }
}

// Both states are in the markup and CSS shows the right one (dark: variant in globals.css), so
// the server needs no knowledge of the theme and nothing flickers on hydration.
export function ThemeToggle() {
  useEffect(() => {
    const onStorage = (e: StorageEvent) => {
      if (e.key === THEME_KEY || e.key === null) apply(e.newValue);
    };
    addEventListener("storage", onStorage);
    return () => removeEventListener("storage", onStorage);
  }, []);

  const icon = {
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 1.5,
    strokeLinecap: "round",
    strokeLinejoin: "round",
    "aria-hidden": true,
    className: "h-[1.125rem] w-[1.125rem]",
  } as const;

  return (
    <button
      type="button"
      onClick={toggle}
      className="-mr-2.5 inline-flex h-10 w-10 shrink-0 cursor-pointer items-center justify-center rounded-full text-muted transition-colors hover:bg-surface hover:text-foreground focus-visible:outline-2 focus-visible:outline-foreground"
    >
      <span className="dark:hidden">
        <svg {...icon}>
          <path d="M20.5 14.2A8.5 8.5 0 0 1 9.8 3.5a8.5 8.5 0 1 0 10.7 10.7Z" />
        </svg>
        <span className="sr-only">Dunkles Design einschalten</span>
      </span>
      <span className="hidden dark:inline">
        <svg {...icon}>
          <circle cx="12" cy="12" r="4" />
          <path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4" />
        </svg>
        <span className="sr-only">Helles Design einschalten</span>
      </span>
    </button>
  );
}
