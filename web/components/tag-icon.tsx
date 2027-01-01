import type { ReactNode } from "react";
import type { TagId } from "@/lib/jobs";

// The shape says what a job fact means, so colour never has to carry it alone. Working time is
// one circle filled to a different level: full, half, quarter.
const clock = (sector: ReactNode) => (
  <>
    <circle cx="8" cy="8" r="6" />
    {sector}
  </>
);
const solid = { fill: "currentColor", stroke: "none" } as const;

const SHAPES: Record<TagId, ReactNode> = {
  vollzeit: clock(<circle cx="8" cy="8" r="3.75" {...solid} />),
  teilzeit: clock(<path d="M8 4.25a3.75 3.75 0 0 1 0 7.5Z" {...solid} />),
  minijob: clock(<path d="M8 8V4.25A3.75 3.75 0 0 1 11.75 8Z" {...solid} />),
  unbefristet: (
    <path d="M8 8C6.8 6.2 5.8 5.25 4.4 5.25a2.75 2.75 0 0 0 0 5.5C5.8 10.75 6.8 9.8 8 8s2.2-2.75 3.6-2.75a2.75 2.75 0 0 1 0 5.5C10.2 10.75 9.2 9.8 8 8Z" />
  ),
  befristet: <path d="M2.5 4.5a1 1 0 0 1 1-1h9a1 1 0 0 1 1 1v8a1 1 0 0 1-1 1h-9a1 1 0 0 1-1-1ZM2.5 7h11M5.5 2v2.5M10.5 2v2.5" />,
  gehalt: <path d="M12.25 4.3A4.75 4.75 0 1 0 12.25 11.7M2.25 6.75H9M2.25 9.25H8.25" />,
  homeoffice: <path d="M2.25 7.5 8 2.75l5.75 4.75M3.75 6.5v6.75h8.5V6.5M6.75 13.25v-3.5h2.5v3.5" />,
  neu: <path d="M8 2.25 9.4 6.6 13.75 8 9.4 9.4 8 13.75 6.6 9.4 2.25 8 6.6 6.6Z" />,
};

export function TagIcon({ id, className = "" }: { id: TagId; className?: string }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 16 16"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={`h-3.5 w-3.5 shrink-0 ${className}`}
    >
      {SHAPES[id]}
    </svg>
  );
}
