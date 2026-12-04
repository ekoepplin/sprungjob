// Run: node --test .pi/extensions/gcp-terraform-guard/credentials.test.ts
import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, mkdirSync, rmSync, statSync, writeFileSync, existsSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

// Fake HOME with an owner ADC, set before the module computes its paths.
const home = mkdtempSync(join(tmpdir(), "guard-home-"));
mkdirSync(join(home, ".config/gcloud"), { recursive: true });
const ownerAdc = { type: "authorized_user", client_id: "id", client_secret: "s", refresh_token: "r" };
writeFileSync(join(home, ".config/gcloud/application_default_credentials.json"), JSON.stringify(ownerAdc));
process.env.HOME = home;

const { AGENT_SA, OWNER_PREFIX, CREDENTIAL_VARS, enableAgentReader, disableAgentReader } = await import("./credentials.ts");

test("enable sets impersonation for gcloud and an impersonated ADC for libraries", () => {
  enableAgentReader();
  assert.equal(process.env.CLOUDSDK_AUTH_IMPERSONATE_SERVICE_ACCOUNT, AGENT_SA);
  const file = process.env.GOOGLE_APPLICATION_CREDENTIALS!;
  const adc = JSON.parse(readFileSync(file, "utf8"));
  assert.equal(adc.type, "impersonated_service_account");
  assert.match(adc.service_account_impersonation_url, /agent-reader@dbt-bigquery-core\.iam\.gserviceaccount\.com:generateAccessToken$/);
  assert.deepEqual(adc.source_credentials, ownerAdc);
  assert.equal(statSync(file).mode & 0o777, 0o600);
});

test("disable removes the session ADC file", () => {
  const file = process.env.GOOGLE_APPLICATION_CREDENTIALS!;
  disableAgentReader();
  assert.equal(existsSync(file), false);
});

test("without owner ADC, libraries get a missing file, never the owner's login", () => {
  rmSync(join(home, ".config/gcloud/application_default_credentials.json"));
  enableAgentReader();
  assert.equal(existsSync(process.env.GOOGLE_APPLICATION_CREDENTIALS!), false);
  assert.equal(process.env.CLOUDSDK_AUTH_IMPERSONATE_SERVICE_ACCOUNT, AGENT_SA);
});

test("owner prefix unsets every credential variable", () => {
  for (const v of CREDENTIAL_VARS) assert.ok(OWNER_PREFIX.includes(v));
  assert.match(OWNER_PREFIX, /^unset .*; $/);
});
