// Agents change GCP only through Terraform in infra/ (CLAUDE.md, "GCP changes").
// Blocks mutating gcloud/gsutil/bq/terraform commands in the bash tool and in
// `!` commands. The owner can allow a single command explicitly; without UI it stays blocked.
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { classify } from "./classify.ts";

const HINT = "Change GCP via Terraform in infra/ (branch → PR → plan → apply), see CLAUDE.md section \"GCP changes\".";

async function allowed(command: string, reason: string, ctx: { hasUI: boolean; ui: any }): Promise<boolean> {
  if (!ctx.hasUI) return false;
  const choice = await ctx.ui.select(
    `GCP write outside Terraform (${reason}):\n\n  ${command}\n\n${HINT}`,
    ["Block", "Allow once (owner)"],
  );
  return choice === "Allow once (owner)";
}

export default function (pi: ExtensionAPI) {
  pi.on("tool_call", async (event, ctx) => {
    if (event.toolName !== "bash") return undefined;
    const command = String(event.input.command ?? "");
    const reason = classify(command);
    if (!reason || (await allowed(command, reason, ctx))) return undefined;
    return { block: true, reason: `Blocked: ${reason}. ${HINT}` };
  });

  pi.on("user_bash", async (event, ctx) => {
    const reason = classify(event.command);
    if (!reason || (await allowed(event.command, reason, ctx))) return undefined;
    return {
      result: { output: `Blocked: ${reason}. ${HINT}\n`, exitCode: 1, cancelled: false, truncated: false },
    };
  });
}
