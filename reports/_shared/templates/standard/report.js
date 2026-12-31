// Standard report template: draws the charts from the JSON embedded in the page.
// Desktop: labels at the line ends. Phones (<= 600 px): value chips above the chart (spec §7.5).
(function () {
  "use strict";
  const DATA = JSON.parse(document.getElementById("page-data").textContent);
  const BLOCKS = Object.fromEntries(DATA.blocks.map((b) => [b.id, b]));
  const MONTHS = "ene feb mar abr may jun jul ago sep oct nov dic".split(" ");
  const GREEN = "#2f7d4f", RED = "#b31b28", BLUE = "#0f5c86";
  const MUTED = "#5f656b", GRID = "#e1e4e7", CARD = "#f6f7f8", INK = "#14171a";
  const CONFIG = { displayModeBar: false };
  const state = {};

  const phone = () => window.matchMedia("(max-width: 600px)").matches;
  // Round half away from zero on the decimal text (as factory/fmt.py), not on the binary value:
  // 4.3645 is 4.36449999... in binary, and toFixed alone would give 4,364.
  const es = (v, d) => {
    const r = Number(Math.round(Number(`${Math.abs(v)}e${d}`)) + `e-${d}`);
    return (r !== 0 && v < 0 ? "\u2212" : "") + r.toFixed(d).replace(".", ",");
  };
  window.reportFmt = es;
  const monthLabel = (ym) => `${MONTHS[Number(ym.slice(5, 7)) - 1]} ${ym.slice(0, 4)}`;
  const last = (arr) => arr[arr.length - 1];

  function baseLayout(height, right) {
    return {
      height,
      margin: { l: 38, r: right, t: 8, b: 26 },
      paper_bgcolor: CARD,
      plot_bgcolor: CARD,
      showlegend: false,
      separators: ",.",
      font: { family: "Barlow, Arial, sans-serif", size: 13, color: MUTED },
      xaxis: { showgrid: false, linecolor: "#c3c8cd", tickformat: "%Y", fixedrange: true },
      yaxis: { gridcolor: GRID, zeroline: true, zerolinecolor: "#a9afb5", ticksuffix: " %", fixedrange: true },
      hovermode: "x unified",
    };
  }

  // ---- period controls -------------------------------------------------------------------
  function months(block) {
    const all = new Set();
    (block.series || Object.values(block.headline)).forEach((s) => s.dates.forEach((d) => all.add(d)));
    return [...all].sort();
  }

  function setupPeriod(id, redraw) {
    const ms = months(BLOCKS[id]);
    state[id] = { months: ms, from: 0, to: ms.length - 1 };
    const inputs = document.querySelectorAll(`[data-chart="${id}"] input[type=range]`);
    inputs.forEach((input) => {
      input.min = 0;
      input.max = ms.length - 1;
      input.value = input.dataset.role === "from" ? 0 : ms.length - 1;
      input.addEventListener("input", () => {
        const st = state[id];
        const v = Number(input.value);
        if (input.dataset.role === "from") st.from = Math.min(v, st.to - 1);
        else st.to = Math.max(v, st.from + 1);
        document.querySelectorAll(`[data-chart="${id}"] .q button`).forEach((b) => b.classList.remove("on"));
        sync(id);
        redraw();
      });
    });
    document.querySelectorAll(`[data-chart="${id}"] .q button`).forEach((button) => {
      button.addEventListener("click", () => {
        const st = state[id];
        const p = button.dataset.period;
        st.to = ms.length - 1;
        st.from = p === "all" ? 0 : p === "2005" ? Math.max(0, ms.indexOf("2005-01")) : Math.max(0, st.to - Number(p) + 1);
        button.parentNode.querySelectorAll("button").forEach((b) => b.classList.toggle("on", b === button));
        sync(id);
        redraw();
      });
    });
    sync(id);
  }

  function sync(id) {
    const st = state[id];
    document.querySelectorAll(`[data-chart="${id}"] input[data-role=from]`).forEach((i) => (i.value = st.from));
    document.querySelectorAll(`[data-chart="${id}"] input[data-role=to]`).forEach((i) => (i.value = st.to));
    document.querySelectorAll(`[data-chart="${id}"] [data-role=from-label]`).forEach((b) => (b.textContent = monthLabel(st.months[st.from])));
    document.querySelectorAll(`[data-chart="${id}"] [data-role=to-label]`).forEach((b) => (b.textContent = monthLabel(st.months[st.to])));
  }

  // ---- line charts ---------------------------------------------------------------------------
  function visibleSlice(series, id) {
    const st = state[id];
    const from = st.months[st.from], to = st.months[st.to];
    const x = [], y = [];
    series.dates.forEach((d, i) => {
      if (d >= from && d <= to) { x.push(d); y.push(series.values[i]); }
    });
    return { x, y };
  }

  function endLabels(items, lo, hi, height) {
    // Spread the labels so they never overlap: at least 17 px apart in the plot area.
    const gap = ((hi - lo) / Math.max(height - 40, 1)) * 17;
    const sorted = [...items].sort((a, b) => b.y - a.y);
    sorted.forEach((it, i) => {
      it.ly = i && sorted[i - 1].ly - it.y < gap ? sorted[i - 1].ly - gap : it.y;
    });
    return items;
  }

  function drawLines(id, series, opts) {
    const el = document.getElementById(`chart-${id}`);
    const narrow = phone();
    const height = narrow ? (opts.phoneHeight || 260) : opts.height;
    const layout = baseLayout(height, narrow ? 12 : opts.right);
    const traces = [];
    const ends = [];
    series.forEach((s) => {
      const { x, y } = visibleSlice(s, id);
      if (!x.length) return;
      traces.push({
        x, y, type: "scatter", mode: "lines", name: s.label || s.name,
        line: { color: s.color, width: 2, shape: s.shape },
        hovertemplate: `${s.label || s.name}: %{y:.${s.decimals}f} %<extra></extra>`,
      });
      traces.push({ x: [last(x)], y: [last(y)], mode: "markers", hoverinfo: "skip", cliponaxis: false,
        marker: { size: 9, color: s.color, line: { width: 2, color: CARD } } });
      ends.push({ s, x: last(x), y: last(y), ly: last(y) });
    });
    layout.annotations = [];
    layout.shapes = [];
    if (opts.target != null) {
      layout.shapes.push({ type: "line", xref: "paper", x0: 0, x1: 1, y0: opts.target, y1: opts.target,
        line: { color: MUTED, width: 1.3, dash: "dash" } });
      const first = state[id].months[state[id].from];
      layout.annotations.push(narrow
        ? { x: first, y: opts.target, text: "Objetivo actual: 2 %", showarrow: false, xanchor: "left", yshift: 9,
            font: { size: 11, color: MUTED }, bgcolor: "rgba(246,247,248,.85)" }
        : { xref: "paper", x: 1, y: opts.target, text: opts.targetLabel, showarrow: false, xanchor: "left",
            xshift: 9, yshift: -13, font: { size: 13, color: MUTED } });
    }
    const all = traces.filter((t) => t.mode === "lines").flatMap((t) => t.y).filter((v) => v != null);
    const lo = Math.min(...all, 0), hi = Math.max(...all);
    layout.xaxis.range = [state[id].months[state[id].from], `${state[id].months[state[id].to]}-20`];
    if (!narrow) {
      endLabels(ends, lo, hi, height).forEach((e) => layout.annotations.push({
        x: e.x, y: e.ly, text: `${e.s.label || e.s.name}  <b>${es(e.y, e.s.decimals)}</b>`, showarrow: false,
        xanchor: "left", xshift: 9, font: { size: 13, color: INK } }));
    }
    const chips = document.querySelector(`[data-chips="${id}"]`);
    if (chips) {
      chips.innerHTML = ends.map((e) => `<span><i style="background:${e.s.color}"></i>${e.s.label || e.s.name} <b>${es(e.y, e.s.decimals)}\u00a0%</b></span>`).join("");
    }
    if (narrow) layout.xaxis.dtick = "M60";
    layout.width = el.getBoundingClientRect().width;
    Plotly.react(el, traces, layout, CONFIG);
  }

  function rates(id) {
    const block = BLOCKS[id];
    const on = new Set([...document.querySelectorAll(`[data-toggle="${id}"]:checked`)].map((c) => c.value));
    // A toggle shows the hidden series with its name; a toggle that names no series ("Otros
    // tipos del BCE") shows every hidden series that no toggle names.
    const names = new Set(block.series.map((s) => s.name));
    const catchAll = block.toggles.filter((t) => !names.has(t)).some((t) => on.has(t));
    const shown = block.series.filter((s) =>
      s.visible || on.has(s.name) || (catchAll && !block.toggles.includes(s.name)));
    const cls = document.body.classList;
    const height = cls.contains("onepager") ? 290 : cls.contains("print") ? 290 : 330;
    drawLines(id, shown, { height, right: 178, target: block.target, targetLabel: block.target_label });
  }

  function compare(id) {
    const block = BLOCKS[id];
    const chosen = document.querySelector(`[data-measure="${id}"] .on`);
    const measure = chosen ? chosen.dataset.value : "headline";
    const pick = (geo, color) => ({ ...block[measure][geo], color, label: block.countries[geo], decimals: 1 });
    const first = (document.querySelector('[data-compare="first"]') || {}).value || block.default[0];
    const second = (document.querySelector('[data-compare="second"]') || {}).value || "";
    const series = [pick("EA", BLUE), pick(first, RED)];
    if (second && second !== first) series.push(pick(second, GREEN));
    drawLines(id, series, { height: 320, right: 130 });
  }

  // ---- bar charts ----------------------------------------------------------------------------
  function bars(block, from, to, height, left, labels, texts, range) {
    const lab = labels.slice(from, to), val = block.values.slice(from, to);
    return {
      data: [{ type: "bar", orientation: "h", y: lab, x: val, width: 0.64, cliponaxis: false,
        marker: { color: block.colors.slice(from, to), cornerradius: 3 },
        text: texts.slice(from, to), textposition: "outside", textfont: { color: INK, size: 13 },
        hoverinfo: "skip" }],
      layout: { height, margin: { l: left, r: 10, t: 2, b: 2 }, paper_bgcolor: CARD, plot_bgcolor: CARD,
        showlegend: false, font: { family: "Barlow, Arial, sans-serif", size: 13, color: INK },
        xaxis: { visible: false, range, fixedrange: true },
        yaxis: { autorange: "reversed", type: "category", showgrid: false, fixedrange: true } },
    };
  }

  function barChart(id) {
    const block = BLOCKS[id];
    const el = document.getElementById(`chart-${id}`);
    const narrow = phone();
    const max = Math.max(0, ...block.values);
    // Negative inflation: bars go left of zero, so the axis starts below the lowest value.
    const min = Math.min(0, ...block.values);
    const span = (room) => [min < 0 ? min * room : 0, max > 0 ? max * room : 0.5];
    el.innerHTML = "";
    if (block.split && !narrow) {
      el.className = "chart split";
      [[0, block.split], [block.split, block.values.length]].forEach(([a, b]) => {
        const div = document.createElement("div");
        el.appendChild(div);
        const c = bars(block, a, b, 24 * (b - a) + 8, 112, block.labels, block.texts, span(1.12));
        c.layout.width = div.getBoundingClientRect().width;
        Plotly.newPlot(div, c.data, c.layout, CONFIG);
      });
      return;
    }
    el.className = "chart";
    const labels = narrow && block.short_labels ? block.short_labels : block.labels;
    const texts = narrow && block.short_texts ? block.short_texts : block.texts;
    const height = block.split ? 25 * block.values.length + 10 : narrow ? 210 : 190;
    const left = block.split ? 112 : narrow ? 76 : 150;
    const room = block.split ? 1.12 : narrow ? 1.6 : 1.35;
    const c = bars(block, 0, block.values.length, height, left, labels, texts, span(room));
    if (!block.split) c.data[0].text = texts.map((t) => t.replace(/^([^ ]+)/, "<b>$1</b>"));
    c.layout.width = el.getBoundingClientRect().width;
    Plotly.newPlot(div0(el), c.data, c.layout, CONFIG);
  }

  function div0(el) {
    const d = document.createElement("div");
    el.appendChild(d);
    return d;
  }

  // ---- wiring --------------------------------------------------------------------------------
  const draw = {};
  DATA.blocks.forEach((b) => {
    if (!document.getElementById(`chart-${b.id}`)) return; // a page may show only some charts
    if (b.kind === "line") { draw[b.id] = () => rates(b.id); setupPeriod(b.id, draw[b.id]); }
    if (b.kind === "compare") { draw[b.id] = () => compare(b.id); setupPeriod(b.id, draw[b.id]); }
    if (b.kind === "bar") draw[b.id] = () => barChart(b.id);
  });
  document.querySelectorAll("[data-toggle]").forEach((c) => c.addEventListener("change", () => draw[c.dataset.toggle]()));
  document.querySelectorAll("[data-measure] button").forEach((button) => button.addEventListener("click", () => {
    button.parentNode.querySelectorAll("button").forEach((b) => b.classList.toggle("on", b === button));
    draw[button.parentNode.dataset.measure]();
  }));
  document.querySelectorAll("[data-compare]").forEach((s) => s.addEventListener("change", () => {
    DATA.blocks.filter((b) => b.kind === "compare").forEach((b) => draw[b.id]());
  }));
  const edition = document.getElementById("edition");
  // An archived edition is never rewritten, so its built-in list stops at its own month. Served from
  // the site, the report's editions.json adds the newer ones (on file:// the fetch fails: keep it).
  if (edition && window.location.protocol.startsWith("http")) {
    fetch("../../editions.json").then((r) => (r.ok ? r.json() : [])).then((list) => {
      const have = new Set([...edition.options].map((o) => o.value));
      list.filter((e) => !have.has(e.edition)).forEach((e) => {
        const option = new Option(e.label, e.edition);
        const after = [...edition.options].find((o) => o.value < e.edition);
        edition.add(option, after || null);
      });
    }).catch(() => {});
  }
  if (edition) edition.addEventListener("change", () => {
    // Each edition lives in ediciones/AAAAMM/, next to the others (factory/editions.py).
    const id = edition.value;
    if (id !== DATA.edition) window.location.href = `../${id}/dashboard-${id}.html`;
  });
  let wasPhone = phone();
  Object.values(draw).forEach((f) => f());
  let pending = null;
  window.addEventListener("resize", () => {
    clearTimeout(pending);
    pending = setTimeout(() => { wasPhone = phone(); Object.values(draw).forEach((f) => f()); }, 150);
  });
  window.reportReady = true;
})();
