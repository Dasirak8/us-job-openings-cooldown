
(() => {
  "use strict";
  const byId = id => document.getElementById(id);
  const data = JSON.parse(byId("snapshot").textContent);
  const { years, series, comparisons } = data;
  const windows = new Map(comparisons.map(p => [`${p.start_year}-${p.end_year}`, p]));
  const start = byId("start-year");
  const end = byId("end-year");
  const metric = byId("metric");
  const sector = byId("sector");
  const list = byId("rank-list");
  const formatCount = new Intl.NumberFormat("en-US");
  const count = k => formatCount.format(k * 1000);
  const rate = t => `${(t / 10).toFixed(1)}%`;
  const signed = (n, format) => `${n < 0 ? "−" : n > 0 ? "+" : ""}${format(Math.abs(n))}`;
  const deltaCount = n => signed(n, count);
  const deltaRate = t => signed(t, x => `${(x / 10).toFixed(1)} pp`);
  const current = () => windows.get(`${start.value}-${end.value}`);

  function text(tag, value, className) {
    const node = document.createElement(tag);
    node.textContent = value;
    if (className) node.className = className;
    return node;
  }

  function renderTrend(p) {
    const name = sector.value;
    byId("trend-caption").textContent = name;
    byId("trend-body").replaceChildren(...series[name].map(([openings, r], i) => {
      const year = years[i];
      const endpoint = year === p.start_year || year === p.end_year;
      const tr = document.createElement("tr");
      const heading = text("th", year);
      heading.scope = "row";
      if (endpoint) {
        tr.className = "endpoint";
        heading.setAttribute("aria-label", `${year}, ${year === p.start_year ? "start" : "end"} year`);
      }
      tr.append(heading, text("td", count(openings)), text("td", rate(r)));
      return tr;
    }));
    for (const button of list.querySelectorAll("button")) {
      button.setAttribute("aria-pressed", String(button.dataset.sector === name));
    }
    const i = years.indexOf(p.end_year);
    const gap = series[name][i][1] - series.Total[i][1];
    const benchmark = gap ? `${(Math.abs(gap) / 10).toFixed(1)} pp ${gap > 0 ? "above" : "below"} the U.S. rate` : "equal to the U.S. rate";
    byId("sector-context").textContent = `In ${p.end_year}, ${name} was at ${rate(series[name][i][1])}, ${benchmark} (${rate(series.Total[i][1])}).`;
  }

  function renderComparison() {
    for (const opt of start.options) opt.disabled = Number(opt.value) >= Number(end.value);
    for (const opt of end.options) opt.disabled = Number(opt.value) <= Number(start.value);
    const p = current();
    const n = p.national;
    const byRate = metric.value === "rate";
    const key = byRate ? "rate_change_tenths" : "change_k";
    const format = byRate ? deltaRate : deltaCount;
    const rows = [...p.sectors].sort((a, b) => a[key] - b[key] || a.group_name.localeCompare(b.group_name, "en"));
    const max = Math.max(1, ...rows.map(r => Math.abs(r[key])));
    byId("window-label").textContent = `${p.start_year} → ${p.end_year}`;
    byId("national-count").textContent = deltaCount(n.change_k);
    byId("national-rate").textContent = deltaRate(n.rate_change_tenths);
    byId("count-endpoints").textContent = `${count(n.start_k)} → ${count(n.end_k)}`;
    byId("rate-endpoints").textContent = `${rate(series.Total[years.indexOf(p.start_year)][1])} → ${rate(series.Total[years.indexOf(p.end_year)][1])}`;
    byId("rank-unit").textContent = byRate ? "Percentage-point change in the openings rate, largest decline first." : "Change in the number of openings, largest decline first.";
    byId("reconciliation").textContent = byRate ? "Sector rate changes cannot be added to get the national rate change." : `Published U.S. change minus the sum of sector changes: ${deltaCount(p.residual_change_k)} openings.`;
    list.replaceChildren(...rows.map(row => {
      const li = document.createElement("li");
      const button = text("button", "", "rank-button");
      button.type = "button";
      button.dataset.sector = row.group_name;
      const bar = text("span", "", "bar");
      bar.setAttribute("aria-hidden", "true");
      const fill = text("i", "", row[key] > 0 ? "positive" : "");
      const width = 50 * Math.abs(row[key]) / max;
      fill.style.width = `${width}%`;
      fill.style.left = `${row[key] < 0 ? 50 - width : 50}%`;
      bar.append(fill);
      button.append(text("span", row.group_name, "sector-name"), bar, text("strong", format(row[key])));
      button.addEventListener("click", () => {
        sector.value = row.group_name;
        renderTrend(p);
      });
      li.append(button);
      return li;
    }));
    renderTrend(p);
  }

  function download() {
    const p = current();
    const i = years.indexOf(p.start_year);
    const j = years.indexOf(p.end_year);
    const rows = [["start_year", "end_year", "group_name", "start_openings", "end_openings", "change_openings", "start_rate_pct", "end_rate_pct", "rate_change_pp", "share_of_us_count_change_pct"]];
    for (const r of [p.national, ...p.sectors]) {
      const s = series[r.group_name];
      rows.push([p.start_year, p.end_year, r.group_name, r.start_k * 1000, r.end_k * 1000,
        r.change_k * 1000, (s[i][1] / 10).toFixed(1), (s[j][1] / 10).toFixed(1),
        (r.rate_change_tenths / 10).toFixed(1), r.share_of_national_change_pct?.toFixed(4) ?? ""]);
    }
    const eol = String.fromCharCode(13, 10);
    const csv = rows.map(row => row.map(v => `"${String(v).replaceAll('"', '""')}"`).join(",")).join(eol) + eol;
    const href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const a = document.createElement("a");
    a.href = href;
    a.download = `jolts-${p.start_year}-${p.end_year}.csv`;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(href), 30_000);
  }

  for (const y of years) {
    start.add(new Option(y, y));
    end.add(new Option(y, y));
  }
  for (const name of Object.keys(series).filter(name => name !== "Total").sort()) {
    sector.add(new Option(name, name));
  }
  start.value = String(years[1]);
  end.value = String(years.at(-1));
  sector.value = current().sectors[0].group_name;
  byId("coverage").textContent = `${years[0]}–${years.at(-1)}`;
  for (const input of [start, end, metric]) input.addEventListener("change", renderComparison);
  sector.addEventListener("change", () => renderTrend(current()));
  byId("download").addEventListener("click", download);
  renderComparison();
  byId("explorer").hidden = false;
})();
