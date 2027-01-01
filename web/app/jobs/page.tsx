import { Fragment } from "react";
import { FilterRow } from "@/components/filter-row";
import { TagIcon } from "@/components/tag-icon";
import { ThemeToggle } from "@/components/theme-toggle";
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

// Full class strings (not built from parts) so Tailwind finds them.
const ICON_TONE = {
  time: "text-fact-time",
  contract: "text-fact-contract",
  pay: "text-fact-pay",
  remote: "text-fact-remote",
  new: "text-foreground",
} as const;
const SOFT_TONE = {
  time: "bg-fact-time-soft",
  contract: "bg-fact-contract-soft",
  pay: "bg-fact-pay-soft",
  remote: "bg-fact-remote-soft",
  new: "bg-surface",
} as const;

// border-transparent keeps a visible outline in Forced Colors Mode, where backgrounds are dropped.
function Fact({ id, label, soft }: { id: TagId; label: string; soft: boolean }) {
  const group = TAG_GROUP[id];
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border border-transparent py-0.5 pr-2 pl-1.5 text-xs text-foreground ${id === "gehalt" ? "font-semibold" : ""} ${soft ? SOFT_TONE[group] : "bg-surface"}`}
    >
      <TagIcon id={id} className={ICON_TONE[group]} />
      {label}
    </span>
  );
}

const FILTER_GROUPS: { label: string; tones: (typeof TAGS)[number]["group"][] }[] = [
  { label: "Arbeitszeit", tones: ["time"] },
  { label: "Vertrag", tones: ["contract"] },
  { label: "Weitere", tones: ["pay", "remote", "new"] },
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
  // PROTOTYPE, remove before the PR: ?ton=b shows the softly tinted facts.
  const isDev = process.env.NODE_ENV !== "production";
  const soft = isDev && params.ton === "b";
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
        <div className="flex items-center gap-4">
          <span className="hidden text-sm text-muted sm:inline">Jobbörse für Quereinsteiger</span>
          <ThemeToggle />
        </div>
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

        {/* One search bar: the fields share a border and are split by a hairline. */}
        <form className="mt-8 flex flex-col rounded-2xl border border-field bg-card p-1.5 transition-colors focus-within:border-foreground sm:flex-row sm:items-center">
          <input
            type="text"
            name="spezialisierung"
            aria-label="Stichwort"
            defaultValue={spezialisierung}
            placeholder="Beruf oder Stichwort"
            className="h-11 min-w-0 rounded-xl bg-transparent px-4 text-base outline-none placeholder:text-muted focus-visible:bg-surface sm:flex-[3] sm:text-sm"
          />
          <span aria-hidden="true" className="mx-4 h-px bg-line sm:mx-1.5 sm:h-6 sm:w-px" />
          <input
            type="text"
            name="ort"
            aria-label="Ort"
            defaultValue={ort}
            placeholder="Ort"
            className="h-11 min-w-0 rounded-xl bg-transparent px-4 text-base outline-none placeholder:text-muted focus-visible:bg-surface sm:flex-[2] sm:text-sm"
          />
          <button
            type="submit"
            className="mt-1.5 inline-flex h-11 cursor-pointer items-center justify-center rounded-xl bg-foreground px-6 text-sm font-medium text-background transition-opacity hover:opacity-85 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-foreground sm:mt-0 sm:ml-1.5"
          >
            Suchen
          </button>
          {selectedTags.map((t) => (
            <input key={t} type="hidden" name="tag" value={t} />
          ))}
        </form>

        {tagCounts && (
          <FilterRow>
            {FILTER_GROUPS.map((g, i) => (
              <Fragment key={g.label}>
                {i > 0 && <span aria-hidden="true" className="h-4 w-px shrink-0 bg-line" />}
                <div role="group" aria-label={g.label} className="flex shrink-0 gap-1.5">
                  {TAGS.filter((t) => g.tones.includes(t.group)).map((t) => {
                    const active = selectedTags.includes(t.id);
                    const label = t.id === "gehalt" ? "Mit Gehalt" : t.label;
                    const chip =
                      "inline-flex h-9 items-center gap-1.5 whitespace-nowrap rounded-full border px-3.5 text-[0.8125rem] lg:h-8 lg:px-3";
                    // Filters add up (AND): a chip without hits would lead to an empty list.
                    if (!active && tagCounts[t.id] === 0)
                      return (
                        <span key={t.id} className={`${chip} border-transparent text-muted opacity-60`}>
                          <TagIcon id={t.id} />
                          {label}
                          <span className="sr-only"> (keine Treffer)</span>
                        </span>
                      );
                    const next = active
                      ? selectedTags.filter((s) => s !== t.id)
                      : [...selectedTags, t.id];
                    return (
                      <Link
                        key={t.id}
                        scroll={false}
                        href={{ pathname: "/jobs", query: { ort, spezialisierung, tag: next } }}
                        aria-current={active ? "true" : undefined}
                        className={`${chip} transition-colors focus-visible:outline-2 focus-visible:outline-foreground ${active ? "border-foreground bg-foreground text-background" : "border-line bg-card text-foreground hover:border-field"}`}
                      >
                        <TagIcon id={t.id} className={active ? "" : ICON_TONE[t.group]} />
                        {label}
                        {active && (
                          <svg
                            aria-hidden="true"
                            viewBox="0 0 10 10"
                            className="h-2 w-2 opacity-70"
                            stroke="currentColor"
                            strokeWidth="1.5"
                            strokeLinecap="round"
                          >
                            <path d="M1 1l8 8M9 1L1 9" />
                          </svg>
                        )}
                        <span className="sr-only">
                          {active
                            ? " (aktiv, entfernen)"
                            : ` (${tagCounts[t.id].toLocaleString("de-DE")} Treffer)`}
                        </span>
                      </Link>
                    );
                  })}
                </div>
              </Fragment>
            ))}
          </FilterRow>
        )}

        <div className="mt-8">
          {error && <p className="text-muted">{error}</p>}

          {result && result.jobs.length === 0 && (
            <p className="text-muted">Keine Treffer. Andere Filter probieren.</p>
          )}

          {jobs.length > 0 && (
            <p className="mb-5 text-sm text-pretty text-muted">
              <strong className="font-medium text-foreground">Bald auf Sprungjob:</strong> Sieh pro Job,
              wie gut er zu dir passt und welche Skills dir noch fehlen.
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
                        className="relative z-10 inline-flex h-10 min-w-10 shrink-0 items-center justify-center gap-1 rounded-xl border border-line px-3 text-sm font-medium transition-colors hover:border-foreground"
                      >
                        <span className="sr-only lg:not-sr-only">Zur Anzeige</span>
                        <span aria-hidden="true">{"\u2197\uFE0E"}</span>
                        <span className="sr-only">: {job.title} (öffnet in neuem Tab)</span>
                      </a>
                    </div>

                    <div className="mt-auto flex items-end justify-between gap-3">
                      <div className="flex flex-wrap items-center gap-1.5">
                        {isNew(job.publishedAt) && (
                          <span className="rounded-md border border-transparent bg-foreground px-2 py-0.5 text-xs font-medium text-background">
                            Neu
                          </span>
                        )}
                        {/* Salary first: it is what people compare. */}
                        {[...job.tags]
                          .sort((a, b) => Number(b === "gehalt") - Number(a === "gehalt"))
                          .map((t) => (
                            <Fact
                              key={t}
                              id={t}
                              label={t === "gehalt" && job.salary ? job.salary : TAG_LABEL[t]}
                              soft={soft}
                            />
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

      {isDev && (
        <nav className="fixed bottom-4 left-1/2 z-50 flex -translate-x-1/2 gap-1 rounded-2xl bg-foreground p-1.5 text-sm whitespace-nowrap text-background shadow-xl">
          {(["a", "b"] as const).map((v) => (
            <Link
              key={v}
              scroll={false}
              href={{ pathname: "/jobs", query: { ort, spezialisierung, tag: selectedTags, ton: v } }}
              className={`rounded-xl px-3 py-1.5 ${soft === (v === "b") ? "bg-background text-foreground" : ""}`}
            >
              {v === "a" ? "A: Symbol farbig" : "B: Feld getönt"}
            </Link>
          ))}
        </nav>
      )}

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
