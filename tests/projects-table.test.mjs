import test from "node:test";
import assert from "node:assert/strict";
import { effectiveStatus, projectTable } from "../lib/projectTable.mjs";

const now = +new Date("2026-12-18T12:00:00");

test("rows span every period and show year-only projects by year", () => {
  const rows = projectTable(
    [
      {
        project: {
          title: "A",
          url: "/a/",
          status: "active",
          ranges: ["x"],
          tags: ["web"],
        },
        ranges: [
          { start: "2026-12-01", end: "2026-12-10" },
          { start: "2025-06-01", end: "2025-06-01" },
        ],
      },
      {
        project: { title: "B", url: "/b/", status: "archived", tags: [] },
        ranges: [{ start: "2020-01-01", end: "2020-12-31" }],
      },
    ],
    now,
  );
  assert.equal(rows[0].start, "2025-06-01");
  assert.equal(rows[0].end, "2026-12-10");
  assert.equal(rows[0].statusLabel, "Active");
  assert.deepEqual(rows[0].tags, ["web"]);
  assert.equal(rows[1].startLabel, "2020");
  assert.equal(rows[1].status, "archived");
});

test("active only within the last 30 days, otherwise paused", () => {
  assert.equal(effectiveStatus("active", "2026-11-19", now), "active");
  assert.equal(effectiveStatus("active", "2026-11-17", now), "paused");
  assert.equal(effectiveStatus("archived", "2026-12-17", now), "archived");
  assert.equal(
    effectiveStatus("exploration", "2025-01-01", now),
    "exploration",
  );
});
