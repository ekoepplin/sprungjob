import { pageAlternates } from "@/lib/seo";

export const metadata = {
  alternates: pageAlternates("/"),
};

export default function Home() {
  return (
    <div className="flex flex-col">
      <header className="mx-auto flex w-full max-w-6xl items-center justify-between px-6 py-8 sm:px-10">
        <span className="font-display text-xl tracking-tight">Sprungjob</span>
        <a
          href="#so-funktionierts"
          className="text-sm text-muted transition-colors hover:text-foreground"
        >
          So funktioniert&rsquo;s
        </a>
      </header>

      <main className="flex flex-col">
        {/* Hero */}
        <section className="mx-auto w-full max-w-6xl px-6 pt-12 pb-24 sm:px-10 sm:pt-20 sm:pb-32">
          <div className="grid grid-cols-1 items-end gap-16 lg:grid-cols-[1.3fr_1fr]">
            <div>
              <p className="inline-flex items-center gap-2 rounded-full border border-line bg-card px-3 py-1 text-sm text-muted">
                <span aria-hidden="true" className="h-2 w-2 rounded-full bg-accent" />
                Jobbörse für Quereinsteiger
              </p>
              <h1 className="mt-6 text-[12vw] leading-[1] font-semibold tracking-tight sm:text-6xl lg:text-7xl">
                Jobs für
                <br />
                Quereinsteiger.
                <br />
                <span className="text-accent">CVs</span>, die
                <br />
                etwas hermachen.
              </h1>
              <p className="mt-8 max-w-md text-lg text-muted">
                Stellen für Quereinsteiger in Deutschland durchsuchen, einen
                Job auswählen und direkt den passenden Lebenslauf erstellen.
              </p>
              <div className="mt-10 flex flex-wrap items-center gap-6">
                <a
                  href="/jobs"
                  className="inline-flex items-center rounded-xl bg-foreground px-7 py-3.5 text-sm font-medium text-background transition-opacity hover:opacity-85"
                >
                  Jobs ansehen
                </a>
                <a
                  href="#so-funktionierts"
                  className="text-sm text-muted underline decoration-line underline-offset-4 hover:text-foreground hover:decoration-foreground"
                >
                  Wie es funktioniert
                </a>
              </div>
            </div>

            <HeroMockup className="hidden lg:block" />
          </div>
        </section>

        {/* How it works */}
        <section
          id="so-funktionierts"
          className="border-t border-line"
        >
          <div className="mx-auto w-full max-w-6xl px-6 py-24 sm:px-10">
            <h2 className="text-3xl font-semibold tracking-tight sm:text-4xl">
              Drei Schritte.
            </h2>
            <div className="mt-14 grid grid-cols-1 gap-x-12 gap-y-14 sm:grid-cols-3">
              <Step
                number="01"
                title="Suchen"
                body="Offene Stellen für Quereinsteiger-Berufe, live aus der Jobsuche der Bundesagentur für Arbeit."
              />
              <Step
                number="02"
                title="Auswählen"
                body="Ein Job, der passt. Kein endloses Scrollen durch fachfremde Anzeigen."
              />
              <Step
                number="03"
                title="CV erstellen"
                body="Ein Lebenslauf aus deinem Profil — als PDF, bereit zum Versenden."
              />
            </div>
          </div>
        </section>

        {/* CTA band */}
        <section id="jobs" className="border-t border-line bg-surface">
          <div className="mx-auto flex w-full max-w-6xl flex-col items-start gap-8 px-6 py-24 sm:px-10 sm:flex-row sm:items-end sm:justify-between">
            <h2 className="max-w-lg text-3xl font-semibold tracking-tight sm:text-4xl">
              Bereit für den nächsten Schritt?
            </h2>
            <a
              href="/jobs"
              className="inline-flex items-center rounded-xl bg-foreground px-7 py-3.5 text-sm font-medium text-background transition-opacity hover:opacity-85"
            >
              Jobs durchsuchen
            </a>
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

function Step({
  number,
  title,
  body,
}: {
  number: string;
  title: string;
  body: string;
}) {
  return (
    <div>
      <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-surface text-sm font-medium tabular-nums text-muted">
        {number}
      </span>
      <h3 className="mt-4 text-lg font-semibold">{title}</h3>
      <p className="mt-2 text-sm text-muted">{body}</p>
    </div>
  );
}

// Product preview: a job card with tags, and the CV it leads to. Same tag tones and
// accent-as-CV rule as /jobs (#144). Decorative only.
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

      <div className="absolute -left-6 bottom-10 w-72 rounded-2xl border border-line bg-card p-4 shadow-[0_16px_40px_-16px_rgb(0_0_0/0.3)]">
        <p className="text-sm font-semibold">Mitarbeiter Lager (m/w/d)</p>
        <p className="mt-0.5 text-xs text-muted">Logistik GmbH · Berlin</p>
        <div className="mt-3 flex flex-wrap gap-1.5">
          <span className="rounded-md bg-tag-time-bg px-2 py-0.5 text-xs font-medium text-tag-time-fg">Vollzeit</span>
          <span className="rounded-md bg-tag-contract-bg px-2 py-0.5 text-xs font-medium text-tag-contract-fg">Unbefristet</span>
          <span className="rounded-md bg-tag-pay-bg px-2 py-0.5 text-xs font-medium text-tag-pay-fg">16–18 €/Std.</span>
        </div>
        <div className="mt-4 flex justify-end gap-2">
          <span className="rounded-lg bg-accent-soft px-3 py-1.5 text-xs font-medium text-accent-strong">CV erstellen</span>
          <span className="rounded-lg bg-foreground px-3 py-1.5 text-xs font-medium text-background">Zur Anzeige ↗</span>
        </div>
      </div>
    </div>
  );
}
