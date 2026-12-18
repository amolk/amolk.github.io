import { statusLabels } from "./timeline.mjs";

const DAY = 86400000;
/** A project only reads as Active if it was worked on within this many days. */
export const ACTIVE_WITHIN_DAYS = 30;

const monthYear = (iso) =>
  new Date(iso + "T00:00:00").toLocaleDateString("en-US", {
    year: "numeric",
    month: "short",
  });

/** "active" goes stale: past the window it reads as "paused". */
export function effectiveStatus(status, lastActiveIso, now = Date.now()) {
  if (status !== "active") return status;
  const cutoff = now - ACTIVE_WITHIN_DAYS * DAY;
  return Date.parse(lastActiveIso + "T00:00:00") >= cutoff
    ? "active"
    : "paused";
}

/** One row per project on the curve, for the sortable table under it. */
export function projectTable(timelineRows, now = Date.now()) {
  return timelineRows.map(({ project, ranges }) => {
    // Projects dated only by year show just the year.
    const yearOnly = !(project.ranges || []).length;
    const start = ranges.map((r) => r.start).sort()[0];
    const end = ranges
      .map((r) => r.end)
      .sort()
      .at(-1);
    const status = effectiveStatus(project.status, end, now);
    return {
      title: project.title,
      url: project.url,
      summary: project.summary,
      parentLabel: project.parentProject?.title ?? null,
      sourceStatus: project.status,
      status,
      statusLabel: statusLabels[status] ?? status,
      start,
      end,
      startLabel: yearOnly ? start.slice(0, 4) : monthYear(start),
      endLabel: yearOnly ? end.slice(0, 4) : monthYear(end),
      tags: project.tags,
    };
  });
}
