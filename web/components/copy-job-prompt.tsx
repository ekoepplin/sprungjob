"use client";

import { useRef, useState } from "react";
import { agentPrompt, type AgentPromptJob } from "@/lib/agent-prompt";

// The clipboard API needs a secure context and a user gesture; /jobs can be served over plain
// http on a local run. Fall back to a hidden textarea + execCommand.
async function copy(text: string): Promise<boolean> {
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // denied or unavailable: fall through
    }
  }
  const area = document.createElement("textarea");
  area.value = text;
  area.setAttribute("readonly", "");
  area.style.position = "fixed";
  area.style.opacity = "0";
  document.body.appendChild(area);
  area.select();
  const ok = document.execCommand("copy");
  area.remove();
  return ok;
}

const className =
  "inline-flex items-center border border-line px-5 py-2.5 font-mono text-xs uppercase tracking-widest text-foreground transition-colors hover:border-accent hover:text-accent";

export function CopyJobPromptButton({ job }: { job: AgentPromptJob }) {
  const [copied, setCopied] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  return (
    <button
      type="button"
      className={className}
      title="Prompt in die Zwischenablage kopieren, um ihn deinem lokalen KI-Agenten zu zeigen"
      onClick={() => {
        copy(agentPrompt(job)).then((ok) => {
          if (!ok) return;
          setCopied(true);
          clearTimeout(timer.current);
          timer.current = setTimeout(() => setCopied(false), 3000);
        });
      }}
    >
      {copied ? "Kopiert" : "An Prompt kopieren"}
      <span aria-live="polite" className="sr-only">
        {copied ? "Prompt kopiert" : ""}
      </span>
    </button>
  );
}