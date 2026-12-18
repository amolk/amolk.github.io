// Sortable, tag-filterable "All projects" table under the knee.
// Rows carry their sort values as data-* attributes.
(() => {
  const root = document.querySelector("[data-ptable]");
  if (!root) return;
  const tbody = root.querySelector("tbody");
  const rows = [...tbody.rows];
  const heads = [...root.querySelectorAll("th[data-sort-key]")];
  const count = root.querySelector("[data-ptable-count]");
  const filterBar = root.querySelector("[data-ptable-filter]");
  const filterLabel = root.querySelector("[data-ptable-filter-label]");
  const defaultCount = count.textContent;

  // The page is built ahead of time, so drop the active dot from anything
  // that has gone untouched for two months since the build.
  const ACTIVE_WITHIN_DAYS = 61;
  const cutoff = Date.now() - ACTIVE_WITHIN_DAYS * 86400000;
  for (const row of rows) {
    if (Date.parse(row.dataset.end + "T00:00:00") >= cutoff) continue;
    row.querySelector(".ptable-active")?.remove();
    row.querySelector(".ptable-track")?.classList.remove("is-active");
  }

  const byTitle = (a, b) => a.dataset.title.localeCompare(b.dataset.title);
  const sort = (th, dir) => {
    const key = th.dataset.sortKey;
    const sign = dir === "ascending" ? 1 : -1;
    const sorted = [...tbody.rows].sort(
      (a, b) =>
        sign * a.dataset[key].localeCompare(b.dataset[key]) || byTitle(a, b),
    );
    tbody.append(...sorted);
    for (const h of heads) h.removeAttribute("aria-sort");
    th.setAttribute("aria-sort", dir);
  };
  for (const th of heads) {
    th.querySelector("button").addEventListener("click", () => {
      const current = th.getAttribute("aria-sort");
      const first =
        th.dataset.sortFirst === "desc" ? "descending" : "ascending";
      const next = current
        ? current === "ascending"
          ? "descending"
          : "ascending"
        : first;
      sort(th, next);
    });
  }

  const setFilter = (tag) => {
    let shown = 0;
    for (const row of rows) {
      const match = !tag || row.dataset.tags.split("|").includes(tag);
      row.hidden = !match;
      if (match) shown++;
    }
    for (const pill of root.querySelectorAll("tbody [data-tag]")) {
      const on = pill.dataset.tag === tag;
      pill.classList.toggle("is-on", on);
      pill.setAttribute("aria-pressed", String(on));
    }
    filterBar.hidden = !tag;
    filterLabel.textContent = tag || "";
    count.textContent = tag
      ? `${shown} of ${rows.length} projects tagged “${tag}”.`
      : defaultCount;
    const url = new URL(location.href);
    if (tag) url.searchParams.set("tag", tag);
    else url.searchParams.delete("tag");
    history.replaceState(history.state, "", url);
  };
  let active = null;
  tbody.addEventListener("click", (event) => {
    const pill = event.target.closest("[data-tag]");
    if (!pill) return;
    active = active === pill.dataset.tag ? null : pill.dataset.tag;
    setFilter(active);
  });
  root.querySelector("[data-ptable-clear]").addEventListener("click", () => {
    active = null;
    setFilter(null);
    root.querySelector("#ptable-title").scrollIntoView({ block: "nearest" });
  });
  const initial = new URLSearchParams(location.search).get("tag");
  if (
    initial &&
    rows.some((r) => r.dataset.tags.split("|").includes(initial))
  ) {
    active = initial;
    setFilter(active);
  }
})();
