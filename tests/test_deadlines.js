"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

const root = path.resolve(__dirname, "..");
// Stable fixtures: the daily workflow may legitimately change the live dates.
const edition = (year, values, source, aoeFields = []) => ({
  year, ...values, fieldSources: Object.fromEntries(Object.keys(values).map(field => [field, source])),
  deadlineCutoffs: Object.fromEntries(aoeFields.map(field => [field, {date: values[field], zone: "AoE", source}]))
});
const data = { updated: "2026-12-30", conferences: [
  {acronym: "SEA", editions: [edition(2027, {abstract: "2027-02-05", submission: "2027-02-12"}, "https://sea2027.iti.kit.edu/")]},
  {acronym: "ICALP", editions: [edition(2027, {submission: "2027-02-10"}, "https://2027.icalp.org/track-a/", ["submission"])]},
  {acronym: "IWOCA", editions: [edition(2027, {abstract: "2027-02-08", submission: "2027-02-15"}, "https://kam.mff.cuni.cz/conferences/iwoca27/", ["abstract", "submission"])]},
  {acronym: "ESA", editions: [{year: 2027}]}
]};
const source = fs.readFileSync(path.join(root, "app.js"), "utf8");
// Expose the actual browser logic without mounting the timeline or binding its UI.
const pos = source.indexOf('  els.searchInput.addEventListener("input",');
assert.ok(pos > 0);
let time = new Date("2026-12-30T05:00:00Z");
class FixedDate extends Date {
  constructor(...args) { super(...(args.length ? args : [time.getTime()])); }
}
const elements = new Map();
const getElementById = id => {
  if (!elements.has(id)) elements.set(id, {
    textContent: "", classList: { toggle() {} }, setAttribute() {}
  });
  return elements.get(id);
};
const context = { window: { CONFERENCE_DATA: data }, document: { getElementById }, Date: FixedDate };
vm.createContext(context);
vm.runInContext(source.slice(0, pos) + `
  globalThis.deadlineTest = { cutoffExclusive, cutoffDescription,
    upcomingDeadlines, getUpcomingDeadline, deadlineBadge, hasSubmissionWithinDays, updateSummary };
})();`, context);
const t = context.deadlineTest;
const conf = acronym => data.conferences.find(c => c.acronym === acronym);
const ed = acronym => conf(acronym).editions.find(e => e.year === 2027);
function summary(instant) {
  time = new Date(instant);
  t.updateSummary(data.conferences);
  return getElementById("nextDeadlineName").textContent;
}
assert.equal(summary("2026-12-30T05:00:00Z"), "SEA 2027 · 초록");
assert.equal(getElementById("deadline90Count").textContent, "3");
assert.match(getElementById("nextDeadlineDate").textContent, /시간대 미확인/);
assert.equal(t.getUpcomingDeadline(conf("SEA"), new Date("2027-02-06T14:00:00Z")).field, "submission");
assert.equal(t.cutoffExclusive(ed("SEA"), "abstract"), null);
assert.equal(t.cutoffExclusive(ed("ICALP"), "submission").toISOString(), "2027-02-11T12:00:00.000Z");
assert.match(t.cutoffDescription(ed("ICALP"), "submission"), /20:59/);
assert.equal(summary("2027-02-11T00:00:00Z"), "ICALP 2027 · 논문");
assert.equal(t.deadlineBadge(t.getUpcomingDeadline(conf("ICALP"), time), time), "D-day");
assert.equal(t.hasSubmissionWithinDays(conf("ICALP"), 90, time), true);
assert.equal(summary("2027-02-11T12:00:00Z"), "SEA 2027 · 논문");
assert.equal(t.hasSubmissionWithinDays(conf("ICALP"), 90, time), false);
assert.equal(t.cutoffExclusive(ed("IWOCA"), "abstract").toISOString(), "2027-02-09T12:00:00.000Z");
assert.equal(t.getUpcomingDeadline(conf("IWOCA"), new Date("2027-02-09T11:59:59Z")).field, "abstract");
assert.equal(t.getUpcomingDeadline(conf("IWOCA"), new Date("2027-02-09T12:00:00Z")).field, "submission");
assert.equal(t.getUpcomingDeadline(conf("ESA"), time), null);
assert.equal(t.cutoffExclusive({...ed("ICALP"), submission: "2027-02-12"}, "submission"), null);
console.log("CFP deadline regression checks passed.");
