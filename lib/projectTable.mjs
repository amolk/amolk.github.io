import { statusLabels } from "./timeline.mjs";

const DAY = 86400000;

/** "12 days", "5 mo", "2.5 yr": a short, human length for an active-time total. */
export function formatDuration(days) {
  if (days < 60) return `${days} day${days === 1 ? "" : "s"}`;
  if (days < 350) return `${Math.round(days / 30.44)} mo`;
  const years = days / 365.25;
  return `${years < 10 ? Math.round(years * 10) / 10 : Math.round(years)} yr`;
}

const monthYear = (iso) =>
  new Date(iso + "T00:00:00").toLocaleDateString("en-US", {
    year: "numeric",
    month: "short",
  });

/**
 * One row per project on the curve, for the sortable table under it.
 * `days` totals the inclusive days across every active period; projects dated
 * only by year are marked `approx`, since their periods are whole years.
 */
export function projectTable(timelineRows, categoryLabels = {}) {
  return timelineRows.map(({ project, ranges }) => {
    const days = ranges.reduce(
      (sum, r) =>
        sum + Math.round((Date.parse(r.end) - Date.parse(r.start)) / DAY) + 1,
      0,
    );
    const approx = !(project.ranges || []).length;
    const start = ranges.map((r) => r.start).sort()[0];
    const end = ranges
      .map((r) => r.end)
      .sort()
      .at(-1);
    return {
      title: project.title,
      url: project.url,
      summary: project.summary,
      parentLabel: project.parentProject?.title ?? null,
      category: project.category,
      categoryLabel: categoryLabels[project.category] ?? project.category,
      status: project.status,
      statusLabel: statusLabels[project.status] ?? project.status,
      start,
      end,
      startLabel: approx ? start.slice(0, 4) : monthYear(start),
      endLabel: approx ? end.slice(0, 4) : monthYear(end),
      days,
      approx,
      activeLabel: (approx ? "~" : "") + formatDuration(days),
      periods: ranges.length,
      tags: project.tags,
    };
  });
}
