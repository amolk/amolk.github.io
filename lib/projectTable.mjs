const DAY = 86400000;
/** A project counts as active if it was touched within this many days. */
export const ACTIVE_WITHIN_DAYS = 61;

const ms = (iso) => Date.parse(iso + "T00:00:00");
const monthYear = (iso) =>
  new Date(iso + "T00:00:00").toLocaleDateString("en-US", {
    year: "numeric",
    month: "short",
  });

export const isActive = (lastActiveIso, now = Date.now()) =>
  ms(lastActiveIso) >= now - ACTIVE_WITHIN_DAYS * DAY;

/**
 * The table under the curve: one row per project, each with its active
 * periods placed on a shared axis from Jan 1 of the first year to today.
 */
export function projectTable(timelineRows, now = Date.now()) {
  if (!timelineRows.length) return { rows: [], ticks: [] };
  const firstYear = Math.min(
    ...timelineRows.flatMap((row) =>
      row.ranges.map((r) => +r.start.slice(0, 4)),
    ),
  );
  const axisStart = +new Date(firstYear, 0, 1);
  const axisEnd = Math.max(
    now,
    ...timelineRows.flatMap((row) => row.ranges.map((r) => ms(r.end) + DAY)),
  );
  const pct = (t) =>
    Math.round(((t - axisStart) / (axisEnd - axisStart)) * 10000) / 100;
  const lastYear = new Date(axisEnd).getFullYear();
  const ticks = [];
  for (let y = Math.ceil(firstYear / 5) * 5; y <= lastYear; y += 5)
    ticks.push({ year: y, left: pct(+new Date(y, 0, 1)) });

  const rows = timelineRows.map(({ project, ranges }) => {
    // Projects dated only by year show just the year.
    const yearOnly = !(project.ranges || []).length;
    const label = (iso) => (yearOnly ? iso.slice(0, 4) : monthYear(iso));
    const sorted = [...ranges].sort((a, b) => a.start.localeCompare(b.start));
    const start = sorted[0].start;
    const end = sorted
      .map((r) => r.end)
      .sort()
      .at(-1);
    const startLabel = label(start);
    const endLabel = label(end);
    return {
      title: project.title,
      url: project.url,
      summary: project.summary,
      parentLabel: project.parentProject?.title ?? null,
      active: isActive(end, now),
      start,
      end,
      span:
        startLabel === endLabel ? startLabel : `${startLabel} – ${endLabel}`,
      periods: sorted.map((r) => {
        const left = pct(ms(r.start));
        return {
          left,
          width: Math.max(pct(ms(r.end) + DAY) - left, 0),
          title:
            label(r.start) === label(r.end)
              ? label(r.start)
              : `${label(r.start)} – ${label(r.end)}`,
        };
      }),
      tags: project.tags,
    };
  });
  return { rows, ticks };
}
