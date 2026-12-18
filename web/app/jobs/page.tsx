import Link from "next/link";
import { pageAlternates } from "@/lib/seo";
import { searchDesignJobs } from "@/lib/jobsuche";
import { searchTaggedJobs, isNew, TAGS, type TagId, type TaggedJob } from "@/lib/jobs";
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
      className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-surface font-mono text-xs text-muted"
    >
      {initial}
    </span>
  );
}

const TAG_LABEL = Object.fromEntries(TAGS.map((t) => [t.id, t.label])) as Record<TagId, string>;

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

  // Local prototype (#144): with JOBS_DATA_FILE set, search our tagged export instead of the
  // live Jobsuche API.
  const tagged = Boolean(process.env.JOBS_DATA_FILE);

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
        <span className="font-mono text-xs uppercase tracking-widest text-muted">
          Jobbörse für Quereinsteiger
        </span>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-6 pb-24 sm:px-10">
        <div className="flex flex-wrap items-baseline justify-between gap-3 border-b border-line pb-5">
          <h1 className="font-display text-3xl tracking-tight">
            Jobs für Quereinsteiger.
          </h1>
          {result && result.total > 0 && (
            <p className="font-mono text-xs uppercase tracking-widest text-muted">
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
            className="w-full border-b border-line bg-transparent px-1 py-2 text-sm outline-none placeholder:text-muted/60 focus:border-accent sm:w-40"
          />
          <input
            type="text"
            name="spezialisierung"
            aria-label="Stichwort"
            defaultValue={spezialisierung}
            placeholder="Stichwort"
            className="w-full border-b border-line bg-transparent px-1 py-2 text-sm outline-none placeholder:text-muted/60 focus:border-accent sm:w-56"
          />
          <button
            type="submit"
            className="inline-flex items-center self-start bg-accent px-5 py-2 font-mono text-xs uppercase tracking-widest text-accent-ink transition-opacity hover:opacity-90 sm:ml-auto"
          >
            Suchen
          </button>
          {selectedTags.map((t) => (
            <input key={t} type="hidden" name="tag" value={t} />
          ))}
        </form>

        {tagCounts && (
          <nav aria-label="Filter" className="mt-5 flex flex-wrap gap-2">
            {TAGS.map((t) => {
              const active = selectedTags.includes(t.id);
              const next = active
                ? selectedTags.filter((s) => s !== t.id)
                : [...selectedTags, t.id];
              return (
                <Link
                  key={t.id}
                  href={{ pathname: "/jobs", query: { ort, spezialisierung, tag: next } }}
                  aria-current={active ? "true" : undefined}
                  className={`rounded-full border px-3 py-1 font-mono text-[11px] uppercase tracking-widest transition-colors ${active ? "border-accent bg-accent text-accent-ink" : "border-line text-muted hover:border-accent"}`}
                >
                  {t.label}{" "}
                  <span className="opacity-70">{tagCounts[t.id].toLocaleString("de-DE")}</span>
                </Link>
              );
            })}
          </nav>
        )}

        <div className="mt-8">
          {error && <p className="text-muted">{error}</p>}

          {result && result.jobs.length === 0 && (
            <p className="text-muted">Keine Treffer. Andere Filter probieren.</p>
          )}

          {/* Side-by-side card grid: 2 columns from sm, 1 on phones. */}
          {jobs.length > 0 && (
            <ul className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              {jobs.map((job) => (
                <li
                  key={job.refnr}
                  className="flex flex-col gap-3 rounded-lg border border-line p-5"
                >
                  <div className="flex items-start gap-3">
                    <Monogram name={job.company} />
                    <div className="min-w-0">
                      <h2
                        className="line-clamp-2 font-display text-lg leading-snug"
                        title={job.title}
                      >
                        {job.title}
                      </h2>
                      <p className="mt-0.5 truncate text-sm text-muted">
                        {[job.company, job.location].filter(Boolean).join(" · ")}
                      </p>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {isNew(job.publishedAt) && (
                      <span className="rounded-full border border-accent px-2.5 py-0.5 font-mono text-[10px] uppercase tracking-widest text-accent">
                        Neu
                      </span>
                    )}
                    {job.tags.map((t) => (
                      <span
                        key={t}
                        className={`rounded-full border px-2.5 py-0.5 font-mono text-[10px] uppercase tracking-widest ${selectedTags.includes(t) ? "border-accent text-accent" : "border-line text-muted"}`}
                      >
                        {t === "gehalt" && job.salary ? job.salary : TAG_LABEL[t]}
                      </span>
                    ))}
                    <span className="font-mono text-[10px] uppercase tracking-widest text-muted">
                      {relativeGerman(job.publishedAt)}
                    </span>
                  </div>

                  <div className="mt-auto flex items-center gap-3 border-t border-line pt-3">
                    <a
                      href={job.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="font-mono text-xs uppercase tracking-widest text-muted underline decoration-line underline-offset-4 hover:text-foreground hover:decoration-accent"
                    >
                      Zur Anzeige
                      <span className="sr-only">: {job.title} (öffnet in neuem Tab)</span>
                    </a>
                    {/* A plain <a>, not <Link>: /cv needs a full page load to get its own CSP
                        (inline styles for the CV preview iframe). A client-side navigation keeps
                        this page's stricter CSP and the preview renders unstyled. */}
                    <a
                      href={`/cv?${new URLSearchParams({ title: job.title, company: job.company ?? "" })}`}
                      className="ml-auto inline-flex items-center bg-accent px-4 py-2 font-mono text-xs uppercase tracking-widest text-accent-ink transition-opacity hover:opacity-90"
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
                className="font-mono text-xs uppercase tracking-widest text-foreground underline decoration-line underline-offset-4 hover:decoration-accent"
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
