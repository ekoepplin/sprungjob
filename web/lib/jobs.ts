// Job search over our own daily export instead of the live Jobsuche API (#144, ADR 0008).
// Source: JOBS_DATA_FILE (local, scripts/export-jobs-local.sh) or JOBS_GCS_OBJECT (production:
// the private bucket sprungjob-web, read through Vercel OIDC → GCP Workload Identity Federation,
// https://vercel.com/docs/oidc/gcp). The whole file stays on the server; only one page of
// results leaves it.
import { readFile, stat } from "node:fs/promises";
import { gunzipSync } from "node:zlib";
import { getVercelOidcToken } from "@vercel/oidc";
import { ExternalAccountClient } from "google-auth-library";

// group: the kind of information; /jobs groups its filters by it.
export const TAGS = [
  { id: "vollzeit", label: "Vollzeit", group: "time" },
  { id: "teilzeit", label: "Teilzeit", group: "time" },
  { id: "minijob", label: "Minijob", group: "time" },
  { id: "unbefristet", label: "Unbefristet", group: "contract" },
  { id: "befristet", label: "Befristet", group: "contract" },
  { id: "gehalt", label: "Gehalt angegeben", group: "pay" },
  { id: "homeoffice", label: "Homeoffice", group: "remote" },
  { id: "neu", label: "Neu", group: "new" },
] as const;

export type TagId = (typeof TAGS)[number]["id"];

type ExportRow = {
  job_id: string;
  title: string;
  employer_name: string | null;
  main_occupation: string | null;
  city: string | null;
  postal_code: string | null;
  region: string | null;
  first_published_on: string | null;
  salary_unit: string | null;
  salary_from: string | null;
  salary_to: string | null;
  salary_fixed: string | null;
  // dbt export: comma-separated string; the local script: an array.
  tags: string | string[];
  // Skills read from the description (#73). Missing until the export delivers them.
  // Pipe-joined labels, `*` after a label marks a plus: "Führerschein B*|Deutsch".
  requires?: string | null;
  skills?: string | null;
};

// plus: nice to have ("von Vorteil"), not required.
export type JobSkill = { label: string; plus: boolean };

export type TaggedJob = {
  refnr: string;
  title: string;
  company: string | null;
  location: string | null;
  publishedAt: string | null;
  salary: string | null;
  tags: TagId[];
  // requires: one has it or not (licence, language, certificate). skills: what the work asks for.
  // Things every job expects (reliable, flexible) are left out on purpose (#73).
  requires: JobSkill[];
  skills: JobSkill[];
  url: string;
};

export type TaggedSearchResult = {
  jobs: TaggedJob[];
  total: number;
  page: number;
  size: number;
  tagCounts: Record<TagId, number>;
  dataAsOf: string;
};

type Indexed = { job: TaggedJob; haystack: string; place: string };

type Loaded = { version: string; rows: Indexed[]; asOf: string };

let cache: Loaded | null = null;
let checkedAt = 0;
let inFlight: Promise<Loaded> | null = null;

// The export changes once a day. Checking its version at most every 10 minutes keeps GCS calls
// (and egress, which counts against the 10 EUR budget) per instance negligible.
const RECHECK_MS = 10 * 60_000;

function parseSkills(joined: string | null | undefined): JobSkill[] {
  return (joined ?? "")
    .split("|")
    .filter(Boolean)
    .map((s) => (s.endsWith("*") ? { label: s.slice(0, -1), plus: true } : { label: s, plus: false }));
}

export function isNew(publishedAt: string | null): boolean {
  if (!publishedAt) return false;
  return Math.floor((Date.now() - new Date(publishedAt).getTime()) / 86_400_000) <= 1;
}

const euro = (n: number, digits = 0) =>
  n.toLocaleString("de-DE", { minimumFractionDigits: digits, maximumFractionDigits: digits });

// Only plausible amounts become a label; implausible ones (0.01 €/h, 999,999 €/year exist in
// the data) keep only the tag "Gehalt angegeben".
function salaryLabel(r: ExportRow): string | null {
  const hourly = r.salary_unit === "STUNDENLOHN";
  const yearly = r.salary_unit === "JAHRESGEHALT";
  if (!hourly && !yearly) return null;
  const [min, max] = hourly ? [10, 200] : [10_000, 300_000];
  const ok = (v: string | null) => v !== null && Number(v) >= min && Number(v) <= max;
  const fmt = (v: string) => euro(Number(v), hourly && Number(v) % 1 ? 2 : 0);
  const unit = hourly ? "€/Std." : "€/Jahr";
  if (ok(r.salary_fixed)) return `${fmt(r.salary_fixed!)} ${unit}`;
  if (ok(r.salary_from) && ok(r.salary_to) && Number(r.salary_to) > Number(r.salary_from))
    return `${fmt(r.salary_from!)}–${fmt(r.salary_to!)} ${unit}`;
  if (ok(r.salary_from)) return `ab ${fmt(r.salary_from!)} ${unit}`;
  return null;
}

export function hasTaggedSource(): boolean {
  return Boolean(process.env.JOBS_DATA_FILE || process.env.JOBS_GCS_OBJECT);
}

// Fixed values from infra/sprungjob_web.tf; not secrets (the repo is public anyway).
const GCP_PROJECT_NUMBER = "503049677043";
const WEB_READER_SA = "sprungjob-web-reader@dbt-bigquery-core.iam.gserviceaccount.com";

let authClient: ReturnType<typeof ExternalAccountClient.fromJSON> = null;

async function gcsFetch(path: string): Promise<Response> {
  authClient ??= ExternalAccountClient.fromJSON({
    type: "external_account",
    audience: `//iam.googleapis.com/projects/${GCP_PROJECT_NUMBER}/locations/global/workloadIdentityPools/vercel/providers/vercel`,
    subject_token_type: "urn:ietf:params:oauth:token-type:jwt",
    token_url: "https://sts.googleapis.com/v1/token",
    service_account_impersonation_url: `https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/${WEB_READER_SA}:generateAccessToken`,
    subject_token_supplier: { getSubjectToken: () => getVercelOidcToken() },
  });
  if (!authClient) throw new Error("GCP auth client not created");
  const { token } = await authClient.getAccessToken();
  const res = await fetch(`https://storage.googleapis.com/storage/v1/${path}`, {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
  });
  if (!res.ok) throw new Error(`GCS ${res.status} for ${path}`);
  return res;
}

// The version decides whether to download again: mtime locally, the object generation on GCS
// (a metadata request, no download).
async function readSource(known: string | undefined): Promise<
  { version: string; asOf: string; raw?: ExportRow[] }
> {
  const file = process.env.JOBS_DATA_FILE;
  if (file) {
    const { mtimeMs, mtime } = await stat(file);
    const version = String(mtimeMs);
    if (version === known) return { version, asOf: mtime.toISOString() };
    return { version, asOf: mtime.toISOString(), raw: JSON.parse(await readFile(file, "utf8")) };
  }
  const object = process.env.JOBS_GCS_OBJECT; // "<bucket>/<object>"
  if (!object) throw new Error("neither JOBS_DATA_FILE nor JOBS_GCS_OBJECT set");
  const slash = object.indexOf("/");
  const path = `b/${object.slice(0, slash)}/o/${encodeURIComponent(object.slice(slash + 1))}`;
  const meta: { generation: string; updated: string } = await (
    await gcsFetch(`${path}?fields=generation,updated`)
  ).json();
  if (meta.generation === known) return { version: meta.generation, asOf: meta.updated };
  const gz = Buffer.from(
    await (await gcsFetch(`${path}?alt=media&generation=${meta.generation}`)).arrayBuffer(),
  );
  return {
    version: meta.generation,
    asOf: meta.updated,
    raw: JSON.parse(gunzipSync(gz).toString("utf8")),
  };
}

async function load(): Promise<Loaded> {
  if (cache && Date.now() - checkedAt < RECHECK_MS) return cache;
  // Concurrent requests on a cold instance share one download.
  inFlight ??= refresh().finally(() => {
    inFlight = null;
  });
  return inFlight;
}

async function refresh(): Promise<Loaded> {
  let source: Awaited<ReturnType<typeof readSource>>;
  try {
    source = await readSource(cache?.version);
  } catch (e) {
    if (!cache) throw e;
    // GCS briefly unreachable: keep serving the last export, retry after RECHECK_MS.
    checkedAt = Date.now();
    return cache;
  }
  const { version, asOf, raw } = source;
  checkedAt = Date.now();
  if (!raw) return cache!;
  const rows = raw.map((r) => {
    const job: TaggedJob = {
      refnr: r.job_id,
      title: r.title,
      company: r.employer_name,
      location: r.city,
      publishedAt: r.first_published_on,
      salary: salaryLabel(r),
      tags: (Array.isArray(r.tags) ? r.tags : r.tags.split(",").filter(Boolean)) as TagId[],
      requires: parseSkills(r.requires),
      skills: parseSkills(r.skills),
      // Iteration 1 always links to the BA job page, never to a partner site.
      url: `https://www.arbeitsagentur.de/jobsuche/jobdetail/${encodeURIComponent(r.job_id)}`,
    };
    return {
      job,
      haystack: `${r.title} ${r.main_occupation ?? ""} ${r.employer_name ?? ""}`.toLowerCase(),
      place: `${r.city ?? ""}|${r.postal_code ?? ""}|${r.region ?? ""}`.toLowerCase(),
    };
  });
  // Newest first over all Jobs, not only the visible page.
  rows.sort((a, b) => (b.job.publishedAt ?? "").localeCompare(a.job.publishedAt ?? ""));
  cache = { version, rows, asOf };
  return cache;
}

function hasTag(job: TaggedJob, tag: TagId): boolean {
  return tag === "neu" ? isNew(job.publishedAt) : job.tags.includes(tag);
}

export async function searchTaggedJobs(params: {
  ort?: string;
  spezialisierung?: string;
  tags?: TagId[];
  page?: number;
}): Promise<TaggedSearchResult> {
  const { rows, asOf } = await load();
  const size = 20;
  const page = Math.max(1, params.page ?? 1);
  const words = (params.spezialisierung ?? "").toLowerCase().split(/\s+/).filter(Boolean);
  const ort = (params.ort ?? "").trim().toLowerCase().replace(/[\s-]+/g, "_");
  const selected = params.tags ?? [];

  const matches = rows.filter(
    (r) =>
      words.every((w) => r.haystack.includes(w)) &&
      (!ort || r.place.split("|").some((p) => p.replace(/[\s-]+/g, "_").startsWith(ort))) &&
      selected.every((t) => hasTag(r.job, t)),
  );

  // Per chip: how many of the current matches also carry that tag (filters combine with AND).
  const tagCounts = Object.fromEntries(
    TAGS.map(({ id }) => [id, matches.filter((r) => hasTag(r.job, id)).length]),
  ) as Record<TagId, number>;

  return {
    jobs: matches.slice((page - 1) * size, page * size).map((r) => r.job),
    total: matches.length,
    page,
    size,
    tagCounts,
    dataAsOf: asOf,
  };
}
