import test from "node:test";
import assert from "node:assert/strict";
import { formatDuration, projectTable } from "../lib/projectTable.mjs";

test("active time totals inclusive days across periods and marks year-only projects", () => {
  const rows = projectTable(
    [
      {
        project: {
          title: "A",
          url: "/a/",
          status: "active",
          category: "tool",
          ranges: ["x"],
          tags: [],
        },
        ranges: [
          { start: "2026-01-01", end: "2026-01-10" },
          { start: "2025-06-01", end: "2025-06-01" },
        ],
      },
      {
        project: {
          title: "B",
          url: "/b/",
          status: "archived",
          category: "older",
          tags: [],
        },
        ranges: [{ start: "2020-01-01", end: "2020-12-31" }],
      },
    ],
    { tool: "Tools" },
  );
  assert.equal(rows[0].days, 11);
  assert.equal(rows[0].periods, 2);
  assert.equal(rows[0].start, "2025-06-01");
  assert.equal(rows[0].end, "2026-01-10");
  assert.equal(rows[0].categoryLabel, "Tools");
  assert.equal(rows[0].activeLabel, "11 days");
  assert.equal(rows[1].approx, true);
  assert.equal(rows[1].activeLabel, "~1 yr");
  assert.equal(rows[1].startLabel, "2020");
});

test("durations read as days, months, then years", () => {
  assert.equal(formatDuration(1), "1 day");
  assert.equal(formatDuration(59), "59 days");
  assert.equal(formatDuration(162), "5 mo");
  assert.equal(formatDuration(900), "2.5 yr");
  assert.equal(formatDuration(5000), "14 yr");
});
