import Link from "next/link";
import { pageAlternates } from "@/lib/seo";
import { searchDesignJobs } from "@/lib/jobsuche";
import { relativeGerman } from "@/lib/format";

export const metadata = {
  title: "Jobs — Sprungjob",
  alternates: pageAlternates("/jobs"),
};

function Monogram({ name }: { name: string }) {
  const initials = name
    .split(/\s+/)
    .filter((w) => /^[A-Za-zÄÖÜäöüß]/.test(w))
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join("");
  return (
    <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-surface font-mono text-xs text-muted">
      {initials}
    </span>
  );
}

function Badge({ children }: { children: React.ReactNode }) {
  return (
    <span className="rounded-full border border-line px-2.5 py-0.5 font-mono text-[10px] uppercase tracking-widest text-muted">
      {children}
    </span>
  );
}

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

  let result: Awaited<ReturnType<typeof searchDesignJobs>> | null = null;
  let error: string | null = null;
  try {
    result = await searchDesignJobs({ ort, spezialisierung, page });
  } catch {
    error = "Jobsuche derzeit nicht erreichbar. Bitte später erneut versuchen.";
  }

  const hasMore = result ? page * result.size < result.total : false;

  // Newest first — the Jobsuche API has no server-side sort param, so this
  // only orders the jobs loaded on this page, not all 88k+ results.
  const jobs = result ? [...result.jobs] : [];
  jobs.sort((a, b) => (b.publishedAt ?? "").localeCompare(a.publishedAt ?? ""));

  const isFresh = (publishedAt: string | null) => {
    if (!publishedAt) return false;
    const days = (Date.now() - new Date(publishedAt).getTime()) / 86_400_000;
    return days <= 2;
  };

  return (
    <div className="flex min-h-screen flex-col">
      <header className="mx-auto flex w-full max-w-5xl items-center justify-between px-6 py-6 sm:px-8">
        <Link href="/" className="font-display text-xl tracking-tight">
          Sprungjob
        </Link>
        <span className="font-mono text-xs uppercase tracking-widest text-muted">
          Jobbörse für Quereinsteiger
        </span>
      </header>

      <main className="mx-auto w-full max-w-5xl flex-1 px-6 pb-20 sm:px-8">
        <div className="flex flex-wrap items-baseline justify-between gap-3 border-b border-line pb-5">
          <h1 className="font-display text-3xl tracking-tight">
            Jobs für Quereinsteiger.
          </h1>
          {result && result.total > 0 && (
            <p className="font-mono text-xs uppercase tracking-widest text-muted">
              {result.total.toLocaleString("de-DE")}{" "}
              {result.total === 1 ? "Treffer" : "Treffer"}
            </p>
          )}
        </div>

        <form className="mt-6 flex flex-wrap items-center gap-3">
          <input
            type="text"
            name="ort"
            defaultValue={ort}
            placeholder="Ort"
            className="w-40 border-b border-line bg-transparent px-1 py-2 text-sm outline-none placeholder:text-muted/60 focus:border-accent"
          />
          <input
            type="text"
            name="spezialisierung"
            defaultValue={spezialisierung}
            placeholder="Stichwort"
            className="w-56 border-b border-line bg-transparent px-1 py-2 text-sm outline-none placeholder:text-muted/60 focus:border-accent"
          />
          <button
            type="submit"
            className="ml-auto inline-flex items-center bg-accent px-5 py-2 font-mono text-xs uppercase tracking-widest text-accent-ink transition-opacity hover:opacity-90"
          >
            Suchen
          </button>
        </form>

        <div className="mt-8">
          {error && <p className="text-muted">{error}</p>}

          {result && result.jobs.length === 0 && (
            <p className="text-muted">Keine Treffer. Andere Filter probieren.</p>
          )}

          {/* Side-by-side card grid, hairline separated. */}
          <ul className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            {jobs.map((job) => (
              <li
                key={job.refnr}
                className="flex flex-col gap-3 rounded-lg border border-line bg-background p-5 transition-colors hover:border-accent/50"
              >
                <div className="flex items-start gap-3">
                  <Monogram name={job.company ?? "?"} />
                  <div className="min-w-0">
                    <h2 className="truncate font-display text-lg leading-snug">
                      {job.title}
                    </h2>
                    <p className="mt-0.5 truncate text-sm text-muted">
                      {[job.company, job.location].filter(Boolean).join(" · ")}
                    </p>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {job.location && <Badge>{job.location}</Badge>}
                  {isFresh(job.publishedAt) && (
                    <span className="rounded-full bg-accent/10 px-2.5 py-0.5 font-mono text-[10px] uppercase tracking-widest text-accent">
                      Neu
                    </span>
                  )}
                  <span className="font-mono text-[10px] uppercase tracking-widest text-muted">
                    {relativeGerman(job.publishedAt)}
                  </span>
                </div>

                <div className="mt-auto flex items-center gap-3 border-t border-line pt-3">
                  <a
                    href={job.externalUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="font-mono text-xs uppercase tracking-widest text-muted underline decoration-line underline-offset-4 hover:text-foreground hover:decoration-accent"
                  >
                    Zur Anzeige
                  </a>
                  {/* A plain <a>, not <Link>: /cv needs a full page load to get its own CSP
                      (inline styles for the CV preview iframe). A client-side navigation keeps
                      this page's stricter CSP and the preview renders unstyled. */}
                  <a
                    href={`/cv?${new URLSearchParams({ title: job.title, company: job.company ?? "" })}`}
                    className="ml-auto inline-flex items-center bg-accent px-4 py-2 font-mono text-xs uppercase tracking-widest text-accent-ink transition-opacity hover:opacity-90"
                  >
                    CV erstellen
                  </a>
                </div>
              </li>
            ))}
          </ul>

          {hasMore && (
            <div className="mt-10 flex justify-center">
              <Link
                href={{
                  pathname: "/jobs",
                  query: { ort, spezialisierung, page: page + 1 },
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
        <div className="mx-auto flex w-full max-w-5xl flex-col gap-2 px-6 py-10 text-xs text-muted sm:flex-row sm:items-center sm:justify-between sm:px-8">
          <span>&copy; {new Date().getFullYear()} Sprungjob</span>
          <span>Jobdaten: Jobsuche der Bundesagentur für Arbeit</span>
        </div>
      </footer>
    </div>
  );
}