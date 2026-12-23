// node --test scripts/analytics-report.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  available,
  berlinMidnight,
  collect,
  delta,
  format,
  hostLabel,
  isSpike,
  periods,
} from "./analytics-report.mjs";

const iso = (d) => d.toISOString();

test("berlinMidnight: Winter- und Sommerzeit", () => {
  assert.equal(iso(berlinMidnight(2026, 12, 1)), "2026-11-30T23:00:00.000Z");
  assert.equal(iso(berlinMidnight(2026, 7, 1)), "2026-06-30T22:00:00.000Z");
  // Tag der Umstellung: Mitternacht liegt noch in der Winterzeit
  assert.equal(iso(berlinMidnight(2026, 3, 29)), "2026-03-28T23:00:00.000Z");
});

test("periods: Monat bis heute und gleich langer Vormonatszeitraum", () => {
  const p = periods(new Date("2026-12-23T18:00:00Z"));
  assert.equal(iso(p.mtd.start), "2026-11-30T23:00:00.000Z");
  assert.equal(iso(p.mtdPrev.start), "2026-10-31T23:00:00.000Z");
  assert.equal(p.mtdPrev.end - p.mtdPrev.start, p.mtd.end - p.mtd.start);
  assert.equal(iso(p.weekPrev.end), iso(p.week.start));
});

test("periods: Januar vergleicht mit Dezember des Vorjahres", () => {
  const p = periods(new Date("2027-01-05T12:00:00Z"));
  assert.equal(iso(p.mtdPrev.start), "2026-11-30T23:00:00.000Z");
});

test("periods: Vormonat wird auf sein Monatsende gekappt (31.03. → Feb)", () => {
  const p = periods(new Date("2027-03-31T20:00:00Z"));
  assert.equal(iso(p.mtdPrev.end), iso(berlinMidnight(2027, 3, 1)));
});

test("available: Hobby-Plan liefert nur 31 Tage", () => {
  const now = new Date("2026-12-23T18:00:00Z");
  const p = periods(now);
  assert.equal(available(p.last30, now), true);
  assert.equal(available(p.weekPrev, now), true);
  assert.equal(available(p.mtdPrev, now), false);
  // Am 1. (Vormonat mit 30 Tagen) liegt der Vormonatsbeginn noch im Fenster
  const early = new Date("2026-12-01T06:00:00Z");
  assert.equal(available(periods(early).mtdPrev, early), true);
});

test("delta: Pfeile, Vorzeichen, n/a", () => {
  assert.equal(delta(31, 5), "  ▲ +26");
  assert.equal(delta(3, 8), "  ▼ −5");
  assert.equal(delta(4, 4), "  =");
  assert.equal(delta(33, 20, " pp"), "  ▲ +13 pp");
  assert.equal(delta(1, null), "  n/a");
  assert.equal(delta(1234, 0), "  ▲ +1.234");
});

test("isSpike: viele Aufrufe von wenigen Besuchern", () => {
  assert.equal(isSpike({ views: 124, visitors: 3 }), true);
  assert.equal(isSpike({ views: 68, visitors: 9 }), false);
  assert.equal(isSpike({ views: 20, visitors: 1 }), false);
  assert.equal(isSpike({ views: 40, visitors: 0 }), true);
});

test("hostLabel", () => {
  assert.equal(hostLabel(""), "Direkt");
  assert.equal(hostLabel("www.google.com"), "Google");
  assert.equal(hostLabel("some-very-long-host.example"), "some-very-l");
});

// Fake für `vercel metrics --data`: antwortet je nach Query-Form.
function fakeRun(query, period) {
  const f = query.filter;
  if (query.groupBy?.[0] === "route")
    return { summary: [{ route: "/", v: 32 }, { route: "/jobs", v: 29 }, { route: "/cv", v: 9 }] };
  if (query.groupBy?.[0] === "referrerHostname")
    return {
      summary: [
        { referrerHostname: "", p: 295 },
        { referrerHostname: "google.com", p: 5 },
        { referrerHostname: "t.co", p: 1 },
      ],
    };
  if (query.bucketSeconds)
    return {
      data: [
        { timestamp: "2026-12-18T00:00:00.000Z", v: 3, p: 124 },
        { timestamp: "2026-12-19T00:00:00.000Z", v: 9, p: 68 },
        { timestamp: "2026-12-20T00:00:00.000Z", v: null, p: 0 },
      ],
    };
  const mobile = f.includes("deviceType:mobile");
  const recent = period.start > new Date("2026-12-10T00:00:00Z");
  if (mobile) return { summary: [{ v: recent ? 11 : 2 }] };
  return { summary: [{ v: recent ? 22 : 31, p: recent ? 267 : 298 }] };
}

test("collect + format: Bericht vollständig und handybreit", () => {
  const r = collect(new Date("2026-12-23T18:00:00Z"), fakeRun);
  assert.equal(r.mtdPrev, null);
  const text = format(r);
  for (const line of text.split("\n"))
    assert.ok([...line].length <= 32, `zu lang (${[...line].length}): ${line}`);
  assert.match(text, /^📊 Sprungjob · 23\.12\./);
  assert.match(text, /Monat bis heute \(vs\. Nov\)/);
  assert.match(text, /Besucher +31 +n\/a/);
  assert.match(text, /\(Vormonat > 31 Tage alt\)/);
  assert.match(text, /→ Jobs +29 +91 %/);
  assert.match(text, /→ CV +9 +31 %/);
  assert.match(text, /Direkt +295/);
  assert.doesNotMatch(text, /t\.co/); // < 3 Aufrufe
  assert.match(text, /⚠️ 18\.12\.: 124 Aufrufe von\n3 Besuchern/);
  assert.doesNotMatch(text, /19\.12\.:/);
  assert.ok(!text.endsWith("\n"));
});

test("format: Monatsvergleich mit Delta, wenn Vormonat verfügbar", () => {
  const r = collect(new Date("2026-12-01T06:00:00Z"), fakeRun);
  assert.notEqual(r.mtdPrev, null);
  assert.doesNotMatch(format(r), /Vormonat >/);
});

test("format: leerer Zeitraum ohne Handy-Zeile und ohne Division durch 0", () => {
  const empty = () => ({ summary: [], data: [] });
  const text = format(collect(new Date("2026-12-23T18:00:00Z"), empty));
  assert.match(text, /Besucher +0/);
  assert.doesNotMatch(text, /Handy/);
  assert.doesNotMatch(text, /NaN/);
  assert.doesNotMatch(text, /Herkunft/);
});
