// Sortable "All projects" table under the knee. Rows carry their sort values as data-* attributes.
(() => {
  const root = document.querySelector("[data-ptable]");
  if (!root) return;
  const tbody = root.querySelector("tbody");
  const heads = [...root.querySelectorAll("th[data-sort-key]")];
  const byTitle = (a, b) => a.dataset.title.localeCompare(b.dataset.title);
  const sort = (th, dir) => {
    const { sortKey: key, sortType: type } = th.dataset;
    const sign = dir === "ascending" ? 1 : -1;
    const value = (row) =>
      type === "number" ? Number(row.dataset[key]) : row.dataset[key];
    const rows = [...tbody.rows].sort((a, b) => {
      const x = value(a);
      const y = value(b);
      const order = type === "number" ? x - y : x.localeCompare(y);
      return sign * order || byTitle(a, b);
    });
    tbody.append(...rows);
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
})();
