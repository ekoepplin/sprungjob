import Link from "next/link";
import { pageAlternates } from "@/lib/seo";
import { searchDesignJobs } from "@/lib/jobsuche";
import { hasTaggedSource, searchTaggedJobs, isNew, TAGS, type TagId, type TaggedJob } from "@/lib/jobs";
import { relativeGerman } from "@/lib/format";

export const metadata = {
  title: "Jobs — Sprungjob",
  alternates: pageAlternates("/jobs"),
};

// One initial: avoids "GmbH"-style second letters and empty circles for names
// starting with digits or punctuation.
function Monogram({ name }: { name: string | null }) {
  const initial = name?.match(/[\p{L}\p{N}]/u)?.[0]?.toUpperCase() ?? "·";
  return (
    <span
      aria-hidden="true"
      className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-surface text-sm font-medium text-muted"
    >
      {initial}
    </span>
  );
}

const TAG_LABEL = Object.fromEntries(TAGS.map((t) => [t.id, t.label])) as Record<TagId, string>;
const TAG_GROUP = Object.fromEntries(TAGS.map((t) => [t.id, t.group])) as Record<
  TagId,
  (typeof TAGS)[number]["group"]
>;

// Full class strings (not built from parts) so Tailwind finds them. border-transparent keeps
// a visible outline in Forced Colors Mode, where backgrounds are dropped.
const TONE = {
  time: "bg-tag-time-bg text-tag-time-fg",
  contract: "bg-tag-contract-bg text-tag-contract-fg",
  pay: "bg-tag-pay-bg text-tag-pay-fg",
  remote: "bg-tag-remote-bg text-tag-remote-fg",
  new: "bg-foreground text-background",
} as const;
const DOT = {
  time: "bg-tag-time-fg",
  contract: "bg-tag-contract-fg",
  pay: "bg-tag-pay-fg",
  remote: "bg-tag-remote-fg",
  new: "bg-foreground",
} as const;

const FILTER_GROUPS: { label: string; tones: (typeof TAGS)[number]["group"][]; className: string }[] = [
  { label: "Arbeitszeit", tones: ["time"], className: "grid-cols-3 lg:col-span-3" },
  { label: "Vertrag", tones: ["contract"], className: "grid-cols-2 lg:col-span-2" },
  { label: "Außerdem", tones: ["pay", "remote", "new"], className: "grid-cols-3 lg:col-span-3" },
];

export default async function JobsPage({
  searchParams,
}: {
  searchParams: Promise<{ [key: string]: string | string[] | undefined }>;
}) {
  const params = await searchParams;
  const ort = typeof params.ort === "string" ? params.ort : "";
  const spezialisierung =
    typeof params.spezialisierung === "string" ? params.spezialisierung : "";
  const page = Number(params.page ?? "1") || 1;
  const tagIds = new Set<string>(TAGS.map((t) => t.id));
  const selectedTags = [params.tag ?? []]
    .flat()
    .filter((t): t is TagId => tagIds.has(t));

  // #144: with an export source (JOBS_DATA_FILE locally, JOBS_GCS_OBJECT in production), search
  // our tagged export instead of the live Jobsuche API.
  const tagged = hasTaggedSource();

  let result: { jobs: TaggedJob[]; total: number; size: number } | null = null;
  let tagCounts: Record<TagId, number> | null = null;
  let dataAsOf: string | null = null;
  let error: string | null = null;
  try {
    if (tagged) {
      const r = await searchTaggedJobs({ ort, spezialisierung, tags: selectedTags, page });
      result = r;
      tagCounts = r.tagCounts;
      dataAsOf = r.dataAsOf;
    } else {
      const r = await searchDesignJobs({ ort, spezialisierung, page });
      result = {
        ...r,
        jobs: r.jobs.map((j) => ({ ...j, salary: null, tags: [], url: j.externalUrl })),
      };
    }
  } catch {
    error = "Jobsuche derzeit nicht erreichbar. Bitte später erneut versuchen.";
  }

  const hasMore = result ? page * result.size < result.total : false;

  // Newest first. Live API: no server-side sort param, so this only orders the jobs loaded
  // on this page. Tagged export: already sorted over all Jobs.
  const jobs = result ? [...result.jobs] : [];
  jobs.sort((a, b) => (b.publishedAt ?? "").localeCompare(a.publishedAt ?? ""));

  return (
    <div className="flex min-h-screen flex-col">
      <header className="mx-auto flex w-full max-w-6xl items-center justify-between px-6 py-8 sm:px-10">
        <Link href="/" className="font-display text-xl tracking-tight">
          Sprungjob
        </Link>
        <span className="text-sm text-muted">Jobbörse für Quereinsteiger</span>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-6 pb-24 sm:px-10">
        <div className="flex flex-wrap items-baseline justify-between gap-3">
          <h1 className="font-display text-4xl font-medium tracking-tight sm:text-5xl">
            Jobs für <em className="not-italic text-accent">Quereinsteiger.</em>
          </h1>
          {result && result.total > 0 && (
            <p className="text-sm tabular-nums text-muted">
              {result.total.toLocaleString("de-DE")} Treffer
            </p>
          )}
        </div>

        <form className="mt-6 flex flex-col gap-3 sm:flex-row sm:items-center">
          <input
            type="text"
            name="ort"
            aria-label="Ort"
            defaultValue={ort}
            placeholder="Ort"
            className="w-full rounded-xl border border-field bg-card px-4 py-2.5 text-sm outline-none placeholder:text-muted focus:border-foreground sm:w-48"
          />
          <input
            type="text"
            name="spezialisierung"
            aria-label="Stichwort"
            defaultValue={spezialisierung}
            placeholder="Stichwort"
            className="w-full rounded-xl border border-field bg-card px-4 py-2.5 text-sm outline-none placeholder:text-muted focus:border-foreground sm:flex-1"
          />
          <button
            type="submit"
            className="inline-flex items-center justify-center rounded-xl bg-foreground px-6 py-2.5 text-sm font-medium text-background transition-opacity hover:opacity-85"
          >
            Suchen
          </button>
          {selectedTags.map((t) => (
            <input key={t} type="hidden" name="tag" value={t} />
          ))}
        </form>

        {tagCounts && (
          // Equal tiles in fixed groups: one row of 3 + 2 + 3 on desktop, one row per group below lg.
          <nav aria-label="Filter" className="mt-6 grid gap-2 lg:grid-cols-8 lg:gap-y-0">
            {FILTER_GROUPS.map((g) => (
              <div key={g.label} role="group" aria-label={g.label} className={`grid gap-2 ${g.className}`}>
                <p aria-hidden="true" className="col-span-full hidden text-xs text-muted lg:block">
                  {g.label}
                </p>
                {TAGS.filter((t) => g.tones.includes(t.group)).map((t) => {
                  const active = selectedTags.includes(t.id);
                  const next = active
                    ? selectedTags.filter((s) => s !== t.id)
                    : [...selectedTags, t.id];
                  return (
                    <Link
                      key={t.id}
                      href={{ pathname: "/jobs", query: { ort, spezialisierung, tag: next } }}
                      aria-current={active ? "true" : undefined}
                      className={`flex min-w-0 flex-col items-center rounded-xl border px-1 py-2 text-[0.8125rem] leading-tight transition-colors sm:text-sm sm:leading-tight ${active ? "border-foreground bg-foreground text-background" : "border-field bg-card text-foreground hover:border-foreground"}`}
                    >
                      {/* The card tag says "Gehalt angegeben"; the tile needs the short form. */}
                      <span className="font-medium">{t.id === "gehalt" ? "Mit Gehalt" : t.label}</span>
                      <span className="mt-1 inline-flex items-center gap-1.5 text-xs tabular-nums">
                        {active ? (
                          <span aria-hidden="true">✓</span>
                        ) : (
                          <span aria-hidden="true" className={`h-1.5 w-1.5 rounded-full ${DOT[t.group]}`} />
                        )}
                        <span className={active ? "opacity-70" : "text-muted"}>
                          {tagCounts[t.id].toLocaleString("de-DE")}
                        </span>
                      </span>
                    </Link>
                  );
                })}
              </div>
            ))}
          </nav>
        )}

        <div className="mt-8">
          {error && <p className="text-muted">{error}</p>}

          {result && result.jobs.length === 0 && (
            <p className="text-muted">Keine Treffer. Andere Filter probieren.</p>
          )}

          {jobs.length > 0 && (
            <p className="mb-4 rounded-2xl bg-accent-soft px-5 py-3 text-sm text-accent-strong">
              <strong className="font-semibold">Bald auf Sprungjob:</strong> Sieh pro Job, wie gut er zu
              dir passt und welche Skills dir noch fehlen.
            </p>
          )}

          {/* Side-by-side card grid: 2 columns from sm, 1 on phones. */}
          {jobs.length > 0 && (
            <ul className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              {jobs.map((job) => (
                <li
                  key={job.refnr}
                  className="relative flex flex-col rounded-2xl border border-line bg-card transition-shadow hover:shadow-[0_4px_24px_-8px_rgb(0_0_0/0.12)]"
                >
                  <div className="flex flex-1 flex-col gap-4 p-5">
                    <div className="flex items-start gap-3">
                      <Monogram name={job.company} />
                      <div className="min-w-0 flex-1">
                        <h2
                          className="line-clamp-2 text-base font-semibold leading-snug"
                          title={job.title}
                        >
                          {/* Stretched link: its ::after covers the whole card, so a tap anywhere opens
                              the listing. The buttons below sit above it (relative z-10). */}
                          <a
                            href={job.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="rounded-sm after:absolute after:inset-0 after:rounded-2xl focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-foreground"
                          >
                            {job.title}
                            <span className="sr-only"> (öffnet in neuem Tab)</span>
                          </a>
                        </h2>
                        {job.company && (
                          <p className="mt-0.5 truncate text-sm text-muted">{job.company}</p>
                        )}
                        {/* Own line: a long company name must not cut off the location. */}
                        {job.location && <p className="truncate text-sm">{job.location}</p>}
                      </div>
                      {/* Below lg only the arrow shows, so the title keeps its width. */}
                      <a
                        href={job.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="relative z-10 inline-flex h-10 min-w-10 shrink-0 items-center justify-center gap-1 rounded-xl border border-field px-3 text-sm font-medium transition-colors hover:border-foreground"
                      >
                        <span className="sr-only lg:not-sr-only">Zur Anzeige</span>
                        <span aria-hidden="true">{"\u2197\uFE0E"}</span>
                        <span className="sr-only">: {job.title} (öffnet in neuem Tab)</span>
                      </a>
                    </div>

                    <div className="mt-auto flex items-end justify-between gap-3">
                      <div className="flex flex-wrap items-center gap-1.5">
                        {isNew(job.publishedAt) && (
                          <span className={`rounded-md border border-transparent px-2 py-0.5 text-xs font-medium ${TONE.new}`}>
                            Neu
                          </span>
                        )}
                        {job.tags.map((t) => (
                          <span
                            key={t}
                            className={`rounded-md border border-transparent px-2 py-0.5 text-xs font-medium ${TONE[TAG_GROUP[t]]}`}
                          >
                            {t === "gehalt" && job.salary ? job.salary : TAG_LABEL[t]}
                          </span>
                        ))}
                      </div>
                      <span className="shrink-0 text-xs text-muted">{relativeGerman(job.publishedAt)}</span>
                    </div>
                  </div>

                  {/* What Sprungjob offers for this Job. Only live features: matching (#73) and
                      missing skills (#74) join this row once they ship. */}
                  <div className="flex items-center gap-3 border-t border-line px-5 py-3">
                    {/* A plain <a>, not <Link>: /cv needs a full page load to get its own CSP
                        (inline styles for the CV preview iframe). A client-side navigation keeps
                        this page's stricter CSP and the preview renders unstyled. */}
                    <a
                      href={`/cv?${new URLSearchParams({ title: job.title, company: job.company ?? "" })}`}
                      className="relative z-10 inline-flex items-center rounded-xl border border-transparent bg-accent-soft px-4 py-2 text-sm font-medium text-accent-strong transition-colors hover:bg-accent hover:text-accent-ink"
                    >
                      CV erstellen
                      <span className="sr-only"> für {job.title}</span>
                    </a>
                  </div>
                </li>
              ))}
            </ul>
          )}

          {hasMore && (
            <div className="mt-10 flex justify-center">
              <Link
                href={{
                  pathname: "/jobs",
                  query: { ort, spezialisierung, tag: selectedTags, page: page + 1 },
                }}
                className="rounded-xl border border-field bg-card px-6 py-2.5 text-sm font-medium transition-colors hover:border-foreground"
              >
                Weitere laden
              </Link>
            </div>
          )}
        </div>
      </main>

      <footer className="mt-auto border-t border-line">
        <div className="mx-auto flex w-full max-w-6xl flex-col gap-2 px-6 py-10 text-xs text-muted sm:flex-row sm:items-center sm:justify-between sm:px-10">
          <span>&copy; {new Date().getFullYear()} Sprungjob</span>
          <span>
            Jobdaten: Jobsuche der Bundesagentur für Arbeit
            {dataAsOf && ` · Stand: ${new Date(dataAsOf).toLocaleDateString("de-DE")}`}
          </span>
        </div>
      </footer>
    </div>
  );
}
