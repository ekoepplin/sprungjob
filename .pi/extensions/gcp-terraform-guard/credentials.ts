// Read-only GCP credentials for agent sessions: impersonate agent-reader instead of
// using the owner's login. gcloud/bq/gsutil read CLOUDSDK_AUTH_IMPERSONATE_SERVICE_ACCOUNT;
// client libraries and Terraform read an impersonated ADC file (GOOGLE_APPLICATION_CREDENTIALS).
import { execFile } from "node:child_process";
import { chmodSync, existsSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import { join } from "node:path";

export const AGENT_SA = "agent-reader@dbt-bigquery-core.iam.gserviceaccount.com";
export const CREDENTIAL_VARS = ["CLOUDSDK_AUTH_IMPERSONATE_SERVICE_ACCOUNT", "GOOGLE_APPLICATION_CREDENTIALS"];

const OWNER_ADC = join(homedir(), ".config/gcloud/application_default_credentials.json");
const sessionAdc = join(tmpdir(), `pi-gcp-agent-reader-${process.pid}.json`);

// Prefix for a command the owner allowed explicitly (break-glass): runs with the owner's login.
export const OWNER_PREFIX = `unset ${CREDENTIAL_VARS.join(" ")}; `;

// Sets the environment that bash tool and `!` commands inherit. Never falls back to the
// owner's login: if the ADC file can't be built, client libraries simply have no credentials.
export function enableAgentReader(): void {
  process.env.CLOUDSDK_AUTH_IMPERSONATE_SERVICE_ACCOUNT = AGENT_SA;
  if (existsSync(OWNER_ADC)) {
    const adc = {
      type: "impersonated_service_account",
      service_account_impersonation_url:
        `https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/${AGENT_SA}:generateAccessToken`,
      source_credentials: JSON.parse(readFileSync(OWNER_ADC, "utf8")),
      delegates: [],
    };
    writeFileSync(sessionAdc, JSON.stringify(adc), { mode: 0o600 });
    chmodSync(sessionAdc, 0o600);
  }
  process.env.GOOGLE_APPLICATION_CREDENTIALS = sessionAdc; // missing file = no credentials, never owner
}

export function disableAgentReader(): void {
  rmSync(sessionAdc, { force: true });
}

// Mints one token as agent-reader to prove impersonation works.
export function checkAgentReader(): Promise<string | null> {
  return new Promise((resolve) => {
    execFile("gcloud", ["auth", "print-access-token", `--impersonate-service-account=${AGENT_SA}`],
      { timeout: 30_000 }, (err, _stdout, stderr) => {
        if (!err) return resolve(null);
        const line = stderr.split("\n").find((l) => l.startsWith("ERROR")) ?? err.message;
        resolve(line.slice(0, 200));
      });
  });
}
