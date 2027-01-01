import { TagIcon } from "@/components/tag-icon";
import { ThemeToggle } from "@/components/theme-toggle";
import { pageAlternates } from "@/lib/seo";

export const metadata = {
  alternates: pageAlternates("/"),
};

export default function Home() {
  return (
    <div className="flex flex-col">
      <header className="mx-auto flex w-full max-w-6xl items-center justify-between px-6 py-8 sm:px-10">
        <span className="font-display text-xl tracking-tight">Sprungjob</span>
        <ThemeToggle />
      </header>

      <main className="flex flex-col">
        {/* Hero */}
        <section className="mx-auto w-full max-w-6xl px-6 pt-12 pb-24 sm:px-10 sm:pt-20 sm:pb-32">
          <div className="grid grid-cols-1 items-end gap-14 lg:grid-cols-[1.3fr_1fr] lg:gap-16">
            <div>
              <h1 className="font-display text-[11vw] leading-[0.95] font-medium tracking-tight sm:text-6xl lg:text-7xl">
                Jobs für{" "}
                <em className="not-italic text-accent">Quereinsteiger.</em>
              </h1>
              <p className="mt-8 max-w-md text-lg text-muted">
                Neue Branche, neuer Job: Stellen in ganz Deutschland
                durchsuchen und die passende finden. Auf Wunsch gleich mit
                Lebenslauf.
              </p>
              <div className="mt-10 flex flex-wrap items-center gap-6">
                <a
                  href="/jobs"
                  className="inline-flex items-center gap-2 rounded-xl bg-foreground px-7 py-3.5 text-sm font-medium text-background transition-opacity hover:opacity-85"
                >
                  Jobs ansehen <span aria-hidden="true">{"\u2192"}</span>
                </a>
              </div>
            </div>

            <HeroMockup />
          </div>
        </section>
      </main>

      <footer className="mt-auto border-t border-line">
        <div className="mx-auto flex w-full max-w-6xl flex-col gap-2 px-6 py-10 text-xs text-muted sm:flex-row sm:items-center sm:justify-between sm:px-10">
          <span>&copy; {new Date().getFullYear()} Sprungjob</span>
          <div className="flex items-center gap-4">
            <span>Jobdaten: Jobsuche der Bundesagentur für Arbeit</span>
            <a href="/impressum" className="hover:text-foreground">
              Impressum
            </a>
            <a href="/datenschutz" className="hover:text-foreground">
              Datenschutz
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}

// Product preview: a job card and the CV it leads to. Same layout, icons and
// accent-as-CV rule as the card on /jobs (#144). Decorative only.
function HeroMockup({ className = "" }: { className?: string }) {
  return (
    <div aria-hidden="true" className={`relative mx-auto w-full max-w-sm ${className}`}>
      <div className="ml-auto aspect-[3/4] w-4/5 rounded-2xl border border-line bg-card p-6 shadow-[0_24px_48px_-24px_rgb(0_0_0/0.25)]">
        <div className="flex items-center gap-3">
          <div className="h-10 w-10 shrink-0 rounded-full bg-accent-soft" />
          <div className="flex-1 space-y-1.5">
            <div className="h-2.5 w-3/4 rounded-full bg-foreground/80" />
            <div className="h-1.5 w-1/2 rounded-full bg-muted/50" />
          </div>
        </div>
        <div className="mt-6 h-px w-full bg-line" />
        <div className="mt-6 space-y-3">
          <div className="h-1.5 w-1/3 rounded-full bg-accent" />
          <div className="h-1.5 w-full rounded-full bg-line" />
          <div className="h-1.5 w-5/6 rounded-full bg-line" />
          <div className="h-1.5 w-2/3 rounded-full bg-line" />
          <div className="mt-5 h-1.5 w-1/3 rounded-full bg-accent" />
          <div className="h-1.5 w-full rounded-full bg-line" />
          <div className="h-1.5 w-4/6 rounded-full bg-line" />
        </div>
      </div>

      <div className="absolute -left-2 bottom-10 w-[85%] max-w-72 rounded-2xl sm:-left-6 sm:w-72 border border-line bg-card p-4 shadow-[0_16px_40px_-16px_rgb(0_0_0/0.3)]">
        <div className="flex items-start gap-3">
          <div className="min-w-0 flex-1">
            <p className="text-sm font-semibold">Kundenservice-Berater (m/w/d)</p>
            <p className="mt-0.5 text-xs text-muted">Service GmbH</p>
            <p className="text-xs">Hamburg</p>
          </div>
          <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-line text-xs">{"\u2197\uFE0E"}</span>
        </div>
        <div className="mt-3 flex flex-wrap gap-1 text-[0.6875rem]">
          <span className="inline-flex items-center gap-1 rounded-md bg-surface py-0.5 pr-1.5 pl-1 font-semibold"><TagIcon id="gehalt" className="text-fact-pay" />18 €/Std.</span>
          <span className="inline-flex items-center gap-1 rounded-md bg-surface py-0.5 pr-1.5 pl-1"><TagIcon id="vollzeit" className="text-fact-time" />Vollzeit</span>
          <span className="inline-flex items-center gap-1 rounded-md bg-surface py-0.5 pr-1.5 pl-1"><TagIcon id="unbefristet" className="text-fact-contract" />Unbefristet</span>
        </div>
        <div className="-mx-4 mt-3 border-t border-line px-4 pt-3">
          <span className="inline-flex rounded-lg bg-accent-soft px-3 py-1.5 text-xs font-medium text-accent-strong">CV erstellen</span>
        </div>
      </div>
    </div>
  );
}
