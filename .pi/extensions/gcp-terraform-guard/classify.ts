// Classifies a shell command: does it change GCP outside Terraform?
// Returns a short reason when it does, null for reads and unrelated commands.
// Heuristic by design: false positives cost one confirmation, so it errs toward blocking.

const GCLOUD_LOCAL_GROUPS = new Set(["config", "auth", "components", "info", "help", "version", "topic"]);
const GCLOUD_WRITE_VERBS = new Set([
  "create", "delete", "update", "patch", "deploy", "undelete", "enable", "disable",
  "import", "export", "submit", "publish", "call", "rollback", "resize", "start", "stop",
  "reset", "move", "rename", "cancel", "attach", "detach", "upload", "link", "unlink",
  "rm", "mv", "cp", "rsync", "restore", "replace", "apply",
]);
const GCLOUD_WRITE_PREFIXES = ["add-", "remove-", "set-"];

const GSUTIL_WRITE = new Set(["rm", "mb", "rb", "mv", "setmeta", "compose", "rewrite"]);
const GSUTIL_WRITE_SUB = new Set(["iam", "acl", "defacl", "lifecycle", "label", "versioning", "cors", "logging", "notification", "retention", "web", "kms", "ubla", "pap", "autoclass", "requesterpays", "defstorageclass"]);
const GSUTIL_SUB_READ = new Set(["get"]);

const BQ_WRITE = new Set([
  "mk", "rm", "update", "cp", "load", "insert", "truncate", "undelete",
  "set-iam-policy", "add-iam-policy-binding", "remove-iam-policy-binding", "cancel",
]);
const SQL_WRITE = /\b(create|drop|alter|insert|update|delete|merge|truncate|grant|revoke)\b/i;

const TERRAFORM_WRITE = new Set(["apply", "destroy", "import", "taint", "untaint", "force-unlock", "refresh"]);
const TERRAFORM_STATE_WRITE = new Set(["rm", "mv", "push", "replace-provider"]);

function words(segment: string): string[] {
  return segment.match(/"[^"]*"|'[^']*'|\S+/g) ?? [];
}

// Splits on ; && || | and newlines outside quotes.
function segments(command: string): string[] {
  const out: string[] = [];
  let cur = "";
  let quote: string | null = null;
  for (let i = 0; i < command.length; i++) {
    const c = command[i];
    if (quote) {
      if (c === quote) quote = null;
      cur += c;
    } else if (c === "'" || c === '"') {
      quote = c;
      cur += c;
    } else if (c === ";" || c === "\n" || c === "|" || (c === "&" && command[i + 1] === "&")) {
      out.push(cur);
      cur = "";
      if (command[i + 1] === c) i++;
    } else {
      cur += c;
    }
  }
  out.push(cur);
  return out.map((s) => s.trim()).filter(Boolean);
}

const base = (w: string) => w.split("/").pop() ?? w;
const positional = (ws: string[]) => ws.filter((w) => !w.startsWith("-"));
const unquote = (w: string) => w.replace(/^["']|["']$/g, "");

function gcloud(args: string[]): string | null {
  const pos = positional(args);
  if (pos.length === 0 || GCLOUD_LOCAL_GROUPS.has(pos[0])) return null;
  for (const w of pos) {
    if (w === "cp" || w === "rsync") {
      const last = unquote(pos[pos.length - 1]);
      return last.startsWith("gs://") ? `gcloud ${w} to a bucket` : null;
    }
    if (GCLOUD_WRITE_VERBS.has(w) || GCLOUD_WRITE_PREFIXES.some((p) => w.startsWith(p))) {
      return `gcloud ${w}`;
    }
  }
  return null;
}

function gsutil(args: string[]): string | null {
  const pos = positional(args);
  const [verb, sub] = pos;
  if (!verb) return null;
  if (verb === "cp" || verb === "rsync") {
    return unquote(pos[pos.length - 1]).startsWith("gs://") ? `gsutil ${verb} to a bucket` : null;
  }
  if (GSUTIL_WRITE.has(verb)) return `gsutil ${verb}`;
  if (GSUTIL_WRITE_SUB.has(verb) && sub && !GSUTIL_SUB_READ.has(sub)) return `gsutil ${verb} ${sub}`;
  return null;
}

function bq(args: string[], rest: string): string | null {
  if (args.some((a) => /^--dry_run(=true)?$/.test(a))) return null;
  const verb = positional(args)[0];
  if (!verb) return null;
  if (BQ_WRITE.has(verb)) return `bq ${verb}`;
  if (verb === "query" && SQL_WRITE.test(rest)) return "bq query with DDL/DML/GRANT";
  return null;
}

function terraform(args: string[]): string | null {
  const [verb, sub] = positional(args);
  if (TERRAFORM_WRITE.has(verb)) return `terraform ${verb}`;
  if (verb === "state" && TERRAFORM_STATE_WRITE.has(sub)) return `terraform state ${sub}`;
  return null;
}

export function classify(command: string): string | null {
  for (const seg of segments(command)) {
    const ws = words(seg);
    const i = ws.findIndex((w) => ["gcloud", "gsutil", "bq", "terraform", "tofu"].includes(base(w)));
    if (i < 0) continue;
    const tool = base(ws[i]);
    const args = ws.slice(i + 1);
    const reason =
      tool === "gcloud" ? gcloud(args)
      : tool === "gsutil" ? gsutil(args)
      : tool === "bq" ? bq(args, command.slice(command.indexOf(ws[i])))
      : terraform(args);
    if (reason) return reason;
  }
  return null;
}
