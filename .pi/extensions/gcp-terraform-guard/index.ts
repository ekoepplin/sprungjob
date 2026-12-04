// Agents change GCP only through Terraform in infra/ (CLAUDE.md, "GCP changes").
// 1. GCP credentials in this session are read-only: agent-reader via impersonation.
// 2. Mutating gcloud/gsutil/bq/terraform commands in the bash tool and in `!` commands
//    are blocked. The owner can allow a single command explicitly; it then runs with
//    the owner's login. Without UI it stays blocked.
import { createLocalBashOperations, type ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { classify } from "./classify.ts";
import { AGENT_SA, OWNER_PREFIX, checkAgentReader, disableAgentReader, enableAgentReader } from "./credentials.ts";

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
  pi.on("session_start", async (_event, ctx) => {
    enableAgentReader();
    if (!ctx.hasUI) return;
    // Don't delay startup: check in the background, report when done.
    void checkAgentReader().then((error) =>
      error
        ? ctx.ui.notify(`GCP: impersonating ${AGENT_SA} failed, so GCP calls will fail (no fallback to owner rights). ${error}`, "warning")
        : ctx.ui.notify("GCP: read-only as agent-reader", "info"),
    );
  });

  pi.on("session_shutdown", async () => disableAgentReader());

  pi.on("tool_call", async (event, ctx) => {
    if (event.toolName !== "bash") return undefined;
    const command = String(event.input.command ?? "");
    const reason = classify(command);
    if (!reason) return undefined;
    if (await allowed(command, reason, ctx)) {
      event.input.command = OWNER_PREFIX + command;
      return undefined;
    }
    return { block: true, reason: `Blocked: ${reason}. ${HINT}` };
  });

  pi.on("user_bash", async (event, ctx) => {
    const reason = classify(event.command);
    if (!reason) return undefined;
    if (await allowed(event.command, reason, ctx)) {
      const local = createLocalBashOperations();
      return { operations: { exec: (command, cwd, options) => local.exec(OWNER_PREFIX + command, cwd, options) } };
    }
    return {
      result: { output: `Blocked: ${reason}. ${HINT}\n`, exitCode: 1, cancelled: false, truncated: false },
    };
  });
}
