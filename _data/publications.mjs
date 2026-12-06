import { readFileSync } from "node:fs";

export default function () {
  const { publications, scholar } = JSON.parse(
    readFileSync(new URL("../data/publications.json", import.meta.url), "utf8"),
  );
  // year may be a label like "2026+" for ongoing work; sort on its number.
  const yearOf = (p) => parseInt(p.year, 10);
  const sorted = [...publications].sort(
    (a, b) =>
      yearOf(b) - yearOf(a) ||
      String(b.year).length - String(a.year).length ||
      (b.citations ?? 0) - (a.citations ?? 0),
  );
  return {
    all: publications,
    scholar,
    selected: publications.filter((p) => p.selected),
    sorted,
    years: [...new Set(sorted.map((p) => p.year))].map((year) => ({
      year,
      items: sorted.filter((p) => p.year === year),
    })),
  };
}
