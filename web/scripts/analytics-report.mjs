#!/usr/bin/env node
// Analytics-Kurzbericht aus Vercel Web Analytics, lesbar auf dem Handy (~32 Zeichen breit).
// Liest über `vercel metrics` (Projekt-Link in web/.vercel), nur Produktion, nur lesend.
//
//   node scripts/analytics-report.mjs            # Bericht als Text
//   node scripts/analytics-report.mjs --json     # Rohzahlen als JSON
//   node scripts/analytics-report.mjs --now 2026-12-23T18:00:00Z
//
// Hobby-Plan: Vercel liefert nur die letzten 31 Tage. Ältere Vergleichszeiträume
// erscheinen als "n/a" statt als 0.

import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

export const TZ = "Europe/Berlin";
export const RETENTION_DAYS = 31;
const METRIC = "vercel.analytics.page_view.count";
const DAY_MS = 86_400_000;
// Ein Tag gilt als Test-Verdacht, wenn viele Aufrufe von wenigen Besuchern kommen.
export const SPIKE_MIN_VIEWS = 30;
export const SPIKE_MIN_VIEWS_PER_VISITOR = 15;
export const MIN_REFERRER_VIEWS = 3;
export const FUNNEL = [
  ["/", "Start"],
  ["/jobs", "→ Jobs"],
  ["/cv", "→ CV"],
];

// ---------- Zeit (Berlin) ----------

function berlinParts(date) {
  const p = Object.fromEntries(
    new Intl.DateTimeFormat("en-CA", {
      timeZone: TZ,
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hourCycle: "h23",
    })
      .formatToParts(date)
      .map((x) => [x.type, x.value]),
  );
  return { y: +p.year, m: +p.month, d: +p.day, h: +p.hour, min: +p.minute, s: +p.second };
}

/** UTC-Zeitpunkt von Mitternacht (Berlin) am Kalendertag y-m-d. Monat 1-basiert; Überlauf erlaubt. */
export function berlinMidnight(y, m, d) {
  const guess = Date.UTC(y, m - 1, d);
  const p = berlinParts(new Date(guess));
  const offset = Date.UTC(p.y, p.m - 1, p.d, p.h, p.min, p.s) - guess;
  return new Date(guess - offset);
}

function daysInMonth(y, m) {
  return new Date(Date.UTC(y, m, 0)).getUTCDate();
}

/**
 * Zeiträume des Berichts. Monat bis heute läuft vom 1. (Berlin) bis jetzt;
 * der Vergleich nimmt im Vormonat dieselbe Länge (auf dessen Monatsende gekappt).
 */
export function periods(now) {
  const { y, m, d } = berlinParts(now);
  const mtdStart = berlinMidnight(y, m, 1);
  const elapsed = now - mtdStart;
  const py = m === 1 ? y - 1 : y;
  const pm = m === 1 ? 12 : m - 1;
  const prevStart = berlinMidnight(py, pm, 1);
  const prevMonthEnd = berlinMidnight(y, m, 1);
  const prevEnd = new Date(Math.min(prevStart.getTime() + elapsed, prevMonthEnd.getTime()));
  const weekStart = new Date(now - 7 * DAY_MS);
  return {
    today: { y, m, d },
    prevMonthDays: daysInMonth(py, pm),
    mtd: { start: mtdStart, end: now },
    mtdPrev: { start: prevStart, end: prevEnd },
    week: { start: weekStart, end: now },
    weekPrev: { start: new Date(now - 14 * DAY_MS), end: weekStart },
    last30: { start: new Date(now - 30 * DAY_MS), end: now },
  };
}

/** Liegt der Zeitraum vollständig im Datenfenster des Hobby-Plans? (1 h Puffer) */
export function available(period, now) {
  return period.start.getTime() >= now.getTime() - RETENTION_DAYS * DAY_MS + 3_600_000;
}

// ---------- Abfragen ----------

function defaultRunner(query, period) {
  const out = execFileSync(
    "vercel",
    [
      "metrics",
      "--data",
      "-",
      "--json",
      "-s",
      period.start.toISOString(),
      "-u",
      period.end.toISOString(),
    ],
    { input: JSON.stringify(query), encoding: "utf8", stdio: ["pipe", "pipe", "pipe"] },
  );
  const res = JSON.parse(out);
  if (res.error) throw new Error(`vercel metrics: ${res.error.message}`);
  return res;
}

const uniq = { metric: METRIC, aggregation: "unique", dimensions: ["visitorId"] };
const count = { metric: METRIC, aggregation: "count" };

function q({ filter = "", groupBy, bucketSeconds, metrics }) {
  const base = "environment:production";
  return {
    filter: filter ? `${base} and ${filter}` : base,
    ...(groupBy ? { groupBy } : {}),
    ...(bucketSeconds ? { bucketSeconds } : {}),
    metrics,
    outputs: Object.keys(metrics),
  };
}

function totals(run, period, filter) {
  const s = run(q({ filter, metrics: { v: uniq, p: count } }), period).summary?.[0] ?? {};
  return { visitors: s.v ?? 0, views: s.p ?? 0 };
}

function periodStats(run, period, now) {
  if (!available(period, now)) return null;
  const t = totals(run, period);
  const mobile = totals(run, period, "deviceType:mobile").visitors;
  return { ...t, mobile };
}

/** Alle Zahlen des Berichts. `run(query, period)` ist austauschbar (Tests). */
export function collect(now = new Date(), run = defaultRunner) {
  const p = periods(now);
  const routes = Object.fromEntries(
    (run(q({ groupBy: ["route"], metrics: { v: uniq } }), p.last30).summary ?? []).map((r) => [
      r.route,
      r.v ?? 0,
    ]),
  );
  const referrers = (
    run(q({ groupBy: ["referrerHostname"], metrics: { p: count } }), p.last30).summary ?? []
  )
    .map((r) => ({ host: r.referrerHostname || "", views: r.p ?? 0 }))
    .sort((a, b) => b.views - a.views);
  const days = (
    run(q({ bucketSeconds: 86_400, metrics: { v: uniq, p: count } }), p.last30).data ?? []
  ).map((r) => ({ day: r.timestamp.slice(0, 10), visitors: r.v ?? 0, views: r.p ?? 0 }));
  return {
    now: now.toISOString(),
    periods: p,
    mtd: periodStats(run, p.mtd, now),
    mtdPrev: periodStats(run, p.mtdPrev, now),
    week: periodStats(run, p.week, now),
    weekPrev: periodStats(run, p.weekPrev, now),
    funnel: FUNNEL.map(([route, label]) => ({ route, label, visitors: routes[route] ?? 0 })),
    referrers,
    spikes: days.filter(isSpike),
  };
}

export function isSpike({ views, visitors }) {
  return views >= SPIKE_MIN_VIEWS && views / Math.max(visitors, 1) >= SPIKE_MIN_VIEWS_PER_VISITOR;
}

// ---------- Format ----------

const nf = new Intl.NumberFormat("de-DE");
const W_LABEL = 12;
const W_NUM = 5;

export function delta(cur, prev, unit = "") {
  if (prev == null) return "  n/a";
  const diff = cur - prev;
  if (diff === 0) return "  =";
  const sign = diff > 0 ? "+" : "−";
  return `  ${diff > 0 ? "▲" : "▼"} ${sign}${nf.format(Math.abs(diff))}${unit}`;
}

function row(label, value, suffix = "") {
  return `${label.padEnd(W_LABEL)}${String(value).padStart(W_NUM)}${suffix}`;
}

export function pct(part, whole) {
  return whole ? Math.round((part / whole) * 100) : 0;
}

function ddmm(date) {
  const { d, m } = berlinParts(date);
  return `${String(d).padStart(2, "0")}.${String(m).padStart(2, "0")}.`;
}

function compareBlock(title, cur, prev, note) {
  const lines = [title];
  if (!cur) return [...lines, "keine Daten"];
  const prevMobilePct = prev ? pct(prev.mobile, prev.visitors) : null;
  lines.push(row("Besucher", nf.format(cur.visitors), delta(cur.visitors, prev?.visitors)));
  lines.push(row("Aufrufe", nf.format(cur.views), delta(cur.views, prev?.views)));
  if (cur.visitors) {
    const mp = pct(cur.mobile, cur.visitors);
    lines.push(row("Handy", `${mp} %`, delta(mp, prevMobilePct, " pp")));
  }
  if (!prev && note) lines.push(note);
  return lines;
}

/** Bericht als Text; jede Zeile ≤ 32 Zeichen. */
export function format(r) {
  const now = new Date(r.now);
  const p = r.periods;
  const prevMonthName = new Intl.DateTimeFormat("de-DE", { month: "short", timeZone: TZ })
    .format(p.mtdPrev.start)
    .replace(".", "");
  const out = [`📊 Sprungjob · ${ddmm(now)}`, ""];
  out.push(
    ...compareBlock(
      `📅 Monat bis heute (vs. ${prevMonthName})`,
      r.mtd,
      r.mtdPrev,
      `(Vormonat > ${RETENTION_DAYS} Tage alt)`,
    ),
    "",
  );
  out.push(...compareBlock("🗓 7 Tage (vs. Woche davor)", r.week, r.weekPrev), "");

  out.push("🧭 Weg durch die Seite (30 T.)");
  r.funnel.forEach((f, i) => {
    const suffix = i === 0 ? "" : `  ${pct(f.visitors, r.funnel[i - 1].visitors)} %`;
    out.push(row(f.label, nf.format(f.visitors), suffix));
  });
  out.push("");

  const refs = r.referrers.filter((x) => x.views >= MIN_REFERRER_VIEWS);
  if (refs.length) {
    out.push("🔎 Herkunft (30 T.)");
    for (const x of refs) out.push(row(hostLabel(x.host), nf.format(x.views)));
    out.push("");
  }

  for (const s of r.spikes) {
    const [, m, d] = s.day.split("-");
    out.push(`⚠️ ${d}.${m}.: ${s.views} Aufrufe von`);
    out.push(`${s.visitors} Besuchern – vermutl. Test`);
  }
  while (out.at(-1) === "") out.pop();
  return out.join("\n");
}

export function hostLabel(host) {
  if (!host) return "Direkt";
  const h = host.replace(/^www\./, "");
  const known = { "google.com": "Google", "bing.com": "Bing", "duckduckgo.com": "DuckDuckGo" };
  return (known[h] ?? h).slice(0, W_LABEL - 1);
}

// ---------- CLI ----------

function main(argv) {
  const i = argv.indexOf("--now");
  const now = i >= 0 ? new Date(argv[i + 1]) : new Date();
  if (Number.isNaN(now.getTime())) throw new Error("--now: ungültiges Datum");
  const r = collect(now);
  process.stdout.write((argv.includes("--json") ? JSON.stringify(r, null, 2) : format(r)) + "\n");
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  try {
    main(process.argv.slice(2));
  } catch (e) {
    console.error(String(e.stderr || e.message || e));
    process.exit(1);
  }
}
