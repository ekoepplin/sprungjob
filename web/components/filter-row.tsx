"use client";

import { useEffect, useRef, type ReactNode } from "react";

// One line of chips that scrolls sideways when it does not fit. After a page load an active
// chip may sit outside the visible part, so bring the first one into view.
export function FilterRow({ children }: { children: ReactNode }) {
  const ref = useRef<HTMLElement>(null);
  useEffect(() => {
    const row = ref.current;
    const active = row?.querySelector<HTMLElement>("[aria-current]");
    if (!row || !active) return;
    const r = row.getBoundingClientRect();
    const a = active.getBoundingClientRect();
    if (a.right > r.right - 24 || a.left < r.left) row.scrollLeft += a.left - r.left - 24;
  }, []);
  return (
    <nav
      ref={ref}
      aria-label="Filter"
      className="filter-row relative -mx-6 mt-4 flex items-center gap-3 overflow-x-auto px-6 py-1 sm:-mx-10 sm:px-10 lg:mx-0 lg:px-0"
    >
      {children}
    </nav>
  );
}
