// Job search over our own daily export instead of the live Jobsuche API (#144).
// Local prototype: reads the file written by scripts/export-jobs-local.sh, path from
// JOBS_DATA_FILE. The whole file stays on the server; only one page of results leaves it.
import { readFile, stat } from "node:fs/promises";

// group picks the colour tone: one tone per kind of information, not per tag.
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
  tags: string[];
};

export type TaggedJob = {
  refnr: string;
  title: string;
  company: string | null;
  location: string | null;
  publishedAt: string | null;
  salary: string | null;
  tags: TagId[];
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

let cache: { mtimeMs: number; rows: Indexed[]; asOf: string } | null = null;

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

async function load(): Promise<{ rows: Indexed[]; asOf: string }> {
  const file = process.env.JOBS_DATA_FILE;
  if (!file) throw new Error("JOBS_DATA_FILE not set");
  const { mtimeMs, mtime } = await stat(file);
  if (cache?.mtimeMs === mtimeMs) return cache;
  const raw: ExportRow[] = JSON.parse(await readFile(file, "utf8"));
  const rows = raw.map((r) => {
    const job: TaggedJob = {
      refnr: r.job_id,
      title: r.title,
      company: r.employer_name,
      location: r.city,
      publishedAt: r.first_published_on,
      salary: salaryLabel(r),
      tags: r.tags as TagId[],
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
  cache = { mtimeMs, rows, asOf: mtime.toISOString() };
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
