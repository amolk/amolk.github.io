import test from "node:test";
import assert from "node:assert/strict";
import { isActive, projectTable } from "../lib/projectTable.mjs";

const now = +new Date("2026-12-18T12:00:00");

test("rows place every period on a shared axis from the first year to today", () => {
  const { rows, ticks } = projectTable(
    [
      {
        project: {
          title: "A",
          url: "/a/",
          status: "archived",
          ranges: ["x"],
          tags: ["web"],
        },
        ranges: [
          { start: "2026-12-01", end: "2026-12-10" },
          { start: "2025-06-01", end: "2025-06-01" },
        ],
      },
      {
        project: { title: "B", url: "/b/", status: "active", tags: [] },
        ranges: [{ start: "2000-01-01", end: "2000-12-31" }],
      },
    ],
    now,
  );
  assert.equal(rows[0].start, "2025-06-01");
  assert.equal(rows[0].end, "2026-12-10");
  assert.equal(
    rows[0].active,
    true,
    "active comes from the date, not the status field",
  );
  assert.equal(rows[0].periods.length, 2);
  assert.ok(rows[0].periods[0].left < rows[0].periods[1].left);
  assert.ok(rows[0].periods[1].left + rows[0].periods[1].width <= 100);
  assert.equal(rows[1].periods[0].left, 0);
  assert.equal(rows[1].span, "2000");
  assert.equal(rows[1].active, false);
  assert.deepEqual(
    ticks.map((t) => t.year),
    [2000, 2005, 2010, 2015, 2020, 2025],
  );
});

test("active means touched within the last two months", () => {
  assert.equal(isActive("2026-10-20", now), true);
  assert.equal(isActive("2026-10-15", now), false);
});
