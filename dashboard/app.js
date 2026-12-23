/* Results dashboard: click any mark to cross-filter, with animated transitions */
(function () {
  "use strict";

  var ROOT = window.DASHBOARD_DATA;
  if (!ROOT || !ROOT.datasets) {
    document.body.innerHTML = "<p style='color:#fff;padding:40px'>data.js not loaded</p>";
    return;
  }

  var LINS = ROOT.lins, ALGS = ROOT.algs;
  var DS_KEYS = ROOT.keys || Object.keys(ROOT.datasets);
  var dsParam = (location.search.match(/[?&]ds=([^&]+)/) || [])[1];
  var activeKey = (dsParam && ROOT.datasets[dsParam]) ? dsParam : DS_KEYS[0];
  var D = ROOT.datasets[activeKey];

  var COLOR = { "BSQ": "#22d3ee", "BIP": "#a78bfa", "3D Hilbert": "#fbbf24" };
  var TEXT = "#8b97b3", AXIS_LINE = "rgba(255,255,255,.13)", SPLIT = "rgba(255,255,255,.055)";

  var idx = {}, BASE = null;
  function conf(lin, alg) { return (idx[lin] || {})[alg] || null; }
  function rebuildIndex() {
    idx = {};
    D.configs.forEach(function (c) { (idx[c.lin] = idx[c.lin] || {})[c.alg] = c; });
    BASE = conf("BSQ", "Baseline") ||
      D.configs.filter(function (c) { return c.alg === "Baseline"; })[0] || null;
  }
  rebuildIndex();

  var NOANIM = /[?&]noanim/.test(location.search);
  var AD = NOANIM ? 0 : 850, ADU = NOANIM ? 0 : 620;

  var state = { lin: null, alg: null, yMetric: "time", sort: { key: "ratio", dir: -1 } };

  var tooltipBase = {
    backgroundColor: "rgba(10,15,27,.95)",
    borderColor: "rgba(255,255,255,.14)",
    borderWidth: 1,
    padding: [9, 12],
    textStyle: { color: "#e9eefb", fontSize: 12 },
    extraCssText: "border-radius:10px;backdrop-filter:blur(10px);box-shadow:0 16px 40px -16px rgba(0,0,0,.95);"
  };

  function grad(hex, a1, a2) {
    return new echarts.graphic.LinearGradient(0, 0, 0, 1, [
      { offset: 0, color: hex + (a1 || "ff") },
      { offset: 1, color: hex + (a2 || "33") }
    ]);
  }

  function fmtMB(b) { return (b / 1e6).toFixed(1); }

  /* pick a "nice" tick step so min/max land exactly on ticks */
  function niceAxis(lo, hi, split) {
    var span = Math.max(hi - lo, 1e-9);
    var raw = span / split;
    var mag = Math.pow(10, Math.floor(Math.log10(raw)));
    var norm = raw / mag;
    var step = (norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 5 ? 5 : 10) * mag;
    return {
      min: Math.floor(lo / step) * step,
      max: Math.ceil(hi / step) * step,
      step: step
    };
  }

  var c1 = echarts.init(document.getElementById("chart1"));
  var c2 = echarts.init(document.getElementById("chart2"));
  var c3 = echarts.init(document.getElementById("chart3"));
  var c4 = echarts.init(document.getElementById("chart4"));

  /* ------------------------------ chart 1 ------------------------------ */
  function opt1() {
    var vals = D.configs.filter(function (c) { return c.ratio; }).map(function (c) { return c.ratio; });
    var lo = Math.min.apply(null, vals), hi = Math.max.apply(null, vals);
    var pad = Math.max((hi - lo) * 0.08, 0.003);
    var ax1 = niceAxis(lo - pad, hi + pad, 5);

    return {
      animationDuration: AD,
      animationEasing: "cubicOut",
      animationDurationUpdate: ADU,
      animationEasingUpdate: "cubicInOut",
      grid: { left: 48, right: 14, top: 36, bottom: 30 },
      legend: {
        top: 0, right: 0, icon: "roundRect", itemWidth: 11, itemHeight: 11,
        itemGap: 14, textStyle: { color: TEXT, fontSize: 11 }
      },
      tooltip: Object.assign({}, tooltipBase, {
        trigger: "axis",
        axisPointer: { type: "shadow", shadowStyle: { color: "rgba(255,255,255,.045)" } },
        formatter: function (ps) {
          var out = "<div style='font-size:11px;color:#8b97b3;margin-bottom:6px'>Algorithm: " + ps[0].axisValue + "</div>";
          ps.forEach(function (p) {
            if (p.value == null) return;
            out += "<div style='display:flex;align-items:center;gap:8px;margin:3px 0'>" +
              "<i style='width:8px;height:8px;border-radius:2px;background:" + COLOR[p.seriesName] + "'></i>" +
              "<span style='flex:1'>" + p.seriesName + "</span>" +
              "<b style='font-family:Consolas,monospace'>" + Number(p.value).toFixed(4) + "×</b></div>";
          });
          return out;
        }
      }),
      xAxis: {
        type: "category", data: ALGS, axisTick: { show: false },
        axisLine: { lineStyle: { color: AXIS_LINE } },
        axisLabel: { color: TEXT, fontSize: 11, margin: 12 }
      },
      yAxis: {
        type: "value",
        min: ax1.min, max: ax1.max, interval: ax1.step,
        name: "Ratio (clipped)", nameTextStyle: { color: TEXT, fontSize: 10, padding: [0, 0, 6, 0] },
        axisLabel: { color: TEXT, fontSize: 10, formatter: function (v) { return v.toFixed(2); } },
        splitLine: { lineStyle: { color: SPLIT } }
      },
      series: LINS.map(function (lin, si) {
        var isDim = state.lin && state.lin !== lin;
        var data = ALGS.map(function (alg) {
          var c = conf(lin, alg);
          var isSel = state.lin === lin && state.alg === alg;
          return {
            value: c ? c.ratio : null,
            itemStyle: isSel
              ? { borderColor: "#ffffff", borderWidth: 1.6, shadowBlur: 24, shadowColor: COLOR[lin] }
              : { borderWidth: 0, shadowBlur: 0 }
          };
        });
        var s = {
          name: lin, type: "bar", barWidth: 13, barGap: "16%",
          itemStyle: { color: grad(COLOR[lin]), borderRadius: [4, 4, 0, 0], opacity: isDim ? 0.22 : 1 },
          emphasis: { itemStyle: { shadowBlur: 20, shadowColor: COLOR[lin] } },
          data: data
        };
        if (si === 0 && BASE) {
          s.markLine = {
            silent: true, symbol: "none",
            lineStyle: { color: "rgba(255,255,255,.32)", type: "dashed", width: 1 },
            label: { show: false },
            data: [{ yAxis: BASE.ratio }]
          };
        }
        return s;
      })
    };
  }

  /* ------------------------------ chart 2 ------------------------------ */
  function opt2() {
    var useCost = state.yMetric === "cost";
    var ratios = D.configs.filter(function (c) { return c.ratio; }).map(function (c) { return c.ratio; });
    var rlo = Math.min.apply(null, ratios), rhi = Math.max.apply(null, ratios);
    var rpad = Math.max((rhi - rlo) * 0.12, 0.004);
    var ax2 = niceAxis(rlo - rpad, rhi + rpad, 5);

    var costs = D.configs.filter(function (c) { return c.logcost != null; }).map(function (c) { return c.logcost; });
    var clo = Math.min.apply(null, costs), chi = Math.max.apply(null, costs);

    var yAxis = useCost
      ? {
          type: "value",
          min: niceAxis(clo - 0.3, chi + 0.3, 4).min, max: niceAxis(clo - 0.3, chi + 0.3, 4).max,
          name: "Mean log₂ access cost (bit)",
          nameTextStyle: { color: TEXT, fontSize: 10, padding: [0, 0, 6, 4] },
          axisLabel: { color: TEXT, fontSize: 10, formatter: function (v) { return v.toFixed(1); } },
          splitLine: { lineStyle: { color: SPLIT } },
          axisLine: { lineStyle: { color: AXIS_LINE } }
        }
      : {
          type: "log", min: 0.03, max: 20,
          name: "Execution time (s)", nameTextStyle: { color: TEXT, fontSize: 10, padding: [0, 0, 6, 6] },
          axisLabel: {
            color: TEXT, fontSize: 10,
            showMinLabel: false, showMaxLabel: false,
            formatter: function (v) { return v + "s"; }
          },
          splitLine: { lineStyle: { color: SPLIT } },
          axisLine: { lineStyle: { color: AXIS_LINE } }
        };

    return {
      animationDuration: AD,
      animationDurationUpdate: ADU,
      animationEasingUpdate: "cubicInOut",
      grid: { left: 58, right: 22, top: 40, bottom: 34 },
      legend: {
        top: 0, right: 0, icon: "circle", itemWidth: 9, itemHeight: 9,
        itemGap: 12, textStyle: { color: TEXT, fontSize: 11 }
      },
      tooltip: Object.assign({}, tooltipBase, {
        formatter: function (p) {
          var c = conf(p.data.lin, p.data.alg);
          if (!c) return "";
          return "<div style='font-weight:600;margin-bottom:4px'>" + c.lin + " · " + c.alg + "</div>" +
            "ratio <b style='font-family:Consolas'>" + c.ratio.toFixed(4) + "×</b><br/>" +
            "compressed <b style='font-family:Consolas'>" + fmtMB(c.bytes) + " MB</b><br/>" +
            "time <b style='font-family:Consolas'>" + c.time_s + " s</b><br/>" +
            "mean log₂ cost <b style='font-family:Consolas'>" +
            (c.logcost != null ? c.logcost.toFixed(2) : "—") + "</b>";
        }
      }),
      xAxis: {
        type: "value",
        min: ax2.min, max: ax2.max, interval: ax2.step,
        name: "ratio →", nameLocation: "middle", nameGap: 24,
        nameTextStyle: { color: TEXT, fontSize: 10 },
        axisLabel: { color: TEXT, fontSize: 10, formatter: function (v) { return v.toFixed(3); } },
        splitLine: { lineStyle: { color: SPLIT } },
        axisLine: { lineStyle: { color: AXIS_LINE } }
      },
      yAxis: yAxis,
      series: LINS.map(function (lin) {
        var pts = D.configs.filter(function (c) {
          return c.lin === lin && c.ratio && (useCost ? c.logcost != null : c.time_s != null);
        });
        return {
          name: lin, type: "scatter", z: 10,
          data: pts.map(function (c) {
            var isSel = state.lin === lin && state.alg === c.alg;
            var dim = (state.lin && state.lin !== lin) || (state.alg && !isSel);
            return {
              value: [c.ratio, useCost ? c.logcost : c.time_s], lin: lin, alg: c.alg,
              symbolSize: isSel ? 24 : 14,
              itemStyle: {
                color: COLOR[lin], opacity: isSel ? 1 : (dim ? 0.28 : 0.9),
                borderColor: "rgba(6,10,20,.9)", borderWidth: 2,
                shadowBlur: isSel ? 26 : 8, shadowColor: COLOR[lin]
              },
              label: {
                show: isSel, position: "right", distance: 8,
                formatter: c.alg, color: "#fff", fontSize: 11, fontWeight: 600
              }
            };
          })
        };
      })
    };
  }

  /* ------------------------------ chart 3 ------------------------------ */
  function opt3() {
    var pos = D.locality.positions || [];
    return {
      animationDuration: AD,
      animationDurationUpdate: ADU,
      animationEasingUpdate: "cubicInOut",
      grid: { left: 50, right: 22, top: 34, bottom: 34 },
      legend: {
        top: 0, right: 0, icon: "roundRect", itemWidth: 11, itemHeight: 11,
        itemGap: 14, textStyle: { color: TEXT, fontSize: 11 }
      },
      tooltip: Object.assign({}, tooltipBase, {
        trigger: "axis",
        axisPointer: { type: "line", lineStyle: { color: "rgba(255,255,255,.25)", type: "dashed" } },
        formatter: function (ps) {
          var out = "<div style='font-size:11px;color:#8b97b3;margin-bottom:6px'>list position ≤ " + ps[0].axisValue + "</div>";
          ps.forEach(function (p) {
            out += "<div style='display:flex;gap:8px;margin:3px 0'><i style='width:8px;height:8px;border-radius:2px;background:" +
              COLOR[p.seriesName] + "'></i><span style='flex:1'>" + p.seriesName +
              "</span><b style='font-family:Consolas'>" + Number(p.value[1]).toFixed(1) + "%</b></div>";
          });
          return out;
        }
      }),
      xAxis: {
        type: "log", min: 1, max: 65536,
        name: "list position (log)", nameLocation: "middle", nameGap: 24,
        nameTextStyle: { color: TEXT, fontSize: 10 },
        axisLabel: {
          color: TEXT, fontSize: 10, showMaxLabel: false,
          formatter: function (v) { return v >= 1000 ? (v / 1000) + "k" : v; }
        },
        splitLine: { show: false },
        axisLine: { lineStyle: { color: AXIS_LINE } }
      },
      yAxis: {
        type: "value", min: 0, max: 100,
        name: "cumulative hit rate %", nameTextStyle: { color: TEXT, fontSize: 10, padding: [0, 0, 6, 0] },
        axisLabel: { color: TEXT, fontSize: 10, formatter: "{value}%" },
        splitLine: { lineStyle: { color: SPLIT } }
      },
      series: LINS.filter(function (l) { return D.locality[l]; }).map(function (lin) {
        var isSel = state.lin === lin;
        var dim = state.lin && !isSel;
        return {
          name: lin, type: "line", smooth: 0.35, symbol: "circle", symbolSize: 6,
          showSymbol: false,
          lineStyle: { width: isSel ? 4 : 2, color: COLOR[lin], opacity: dim ? 0.25 : 1, shadowBlur: isSel ? 18 : 0, shadowColor: COLOR[lin] },
          itemStyle: { color: COLOR[lin] },
          areaStyle: isSel ? { opacity: 1, color: grad(COLOR[lin], "44", "00") } : undefined,
          emphasis: { focus: "series" },
          markLine: lin === "BSQ" ? {
            silent: true, symbol: "none",
            lineStyle: { color: "rgba(255,255,255,.28)", type: "dashed" },
            label: { color: "rgba(255,255,255,.6)", fontSize: 10, formatter: function (p) { return p.name; } },
            data: [
              { xAxis: 3277, name: "5%" },
              { xAxis: 6554, name: "10%" }
            ]
          } : undefined,
          data: pos.map(function (p, i) { return [p, D.locality[lin][i] * 100]; })
        };
      })
    };
  }

  /* ------------------------------ chart 4 ------------------------------ */
  function opt4() {
    var all = [];
    LINS.forEach(function (l) { (D.bands[l] || []).forEach(function (v) { all.push(v); }); });
    var lo = Math.min.apply(null, all), hi = Math.max.apply(null, all);
    var pad = Math.max((hi - lo) * 0.18, 0.4);

    return {
      animationDuration: AD,
      animationDurationUpdate: ADU,
      animationEasingUpdate: "cubicInOut",
      grid: { left: 46, right: 16, top: 38, bottom: 30 },
      legend: {
        top: 0, right: 0, icon: "roundRect", itemWidth: 11, itemHeight: 11,
        itemGap: 14, textStyle: { color: TEXT, fontSize: 11 }
      },
      tooltip: Object.assign({}, tooltipBase, {
        trigger: "axis",
        axisPointer: { type: "shadow", shadowStyle: { color: "rgba(255,255,255,.045)" } },
        formatter: function (ps) {
          var out = "<div style='font-size:11px;color:#8b97b3;margin-bottom:6px'>band " + ps[0].axisValue + "</div>";
          ps.forEach(function (p) {
            var v = Number(p.value);
            var col = v >= 0 ? "#34d399" : "#fb7185";
            out += "<div style='display:flex;gap:8px;margin:3px 0'><i style='width:8px;height:8px;border-radius:2px;background:" +
              COLOR[p.seriesName] + "'></i><span style='flex:1'>" + p.seriesName +
              "</span><b style='font-family:Consolas;color:" + col + "'>" + (v > 0 ? "+" : "") + v.toFixed(2) + "%</b></div>";
          });
          return out;
        }
      }),
      xAxis: {
        type: "category", data: D.bands.labels, axisTick: { show: false },
        axisLine: { lineStyle: { color: AXIS_LINE } },
        axisLabel: { color: TEXT, fontSize: 10 }
      },
      yAxis: {
        type: "value",
        min: Math.floor((lo - 0.5) / 2) * 2, max: Math.ceil((hi + 0.5) / 2) * 2,
        name: "gain %", nameTextStyle: { color: TEXT, fontSize: 10, padding: [0, 0, 6, -18] },
        axisLabel: { color: TEXT, fontSize: 10, formatter: "{value}%" },
        splitLine: { lineStyle: { color: SPLIT } }
      },
      series: LINS.map(function (lin) {
        var dim = state.lin && state.lin !== lin;
        return {
          name: lin, type: "bar", barWidth: (D.bands.labels || []).length > 40 ? 2 : 7, barGap: "30%",
          itemStyle: { color: grad(COLOR[lin]), borderRadius: [3, 3, 0, 0], opacity: dim ? 0.2 : 1 },
          emphasis: { itemStyle: { shadowBlur: 16, shadowColor: COLOR[lin] } },
          markLine: lin === "BSQ" ? {
            silent: true, symbol: "none",
            lineStyle: { color: "rgba(255,255,255,.3)", type: "solid", width: 1 },
            label: { show: false }, data: [{ yAxis: 0 }]
          } : undefined,
          data: (D.bands[lin] || []).map(function (v) { return v; })
        };
      })
    };
  }

  /* ------------------------------ KPI ------------------------------ */
  function animateNumber(el, to, digits, suffix) {
    if (NOANIM) { el.textContent = to.toFixed(digits) + (suffix || ""); return; }
    var from = parseFloat(String(el.textContent).replace(/[^\d.-]/g, "")) || 0;
    if (!isFinite(from)) from = 0;
    var t0 = performance.now(), dur = 620;
    function tick(t) {
      var k = Math.min(1, (t - t0) / dur);
      var e = 1 - Math.pow(1 - k, 3);
      var v = from + (to - from) * e;
      el.textContent = v.toFixed(digits) + (suffix || "");
      if (k < 1) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  }

  function bestConfig() {
    if (state.lin && state.alg) return conf(state.lin, state.alg);
    return D.configs.filter(function (c) { return c.ratio; })
      .reduce(function (a, b) { return b.ratio > a.ratio ? b : a; });
  }

  function updateKPI() {
    var c = bestConfig();
    if (!c) return;
    var base = BASE || c;
    var gain = (c.ratio / base.ratio - 1) * 100;

    /* ① locality / hit rate */
    var hEl = document.getElementById("kpiHit");
    var hSub = document.getElementById("kpiHitSub");
    if (c.hit5 != null) {
      hEl.style.color = "";
      animateNumber(hEl, c.hit5 * 100, 1, "%");
      hSub.textContent = "top-10% " + (c.hit10 * 100).toFixed(1) + "% · mean position " + c.rank.toLocaleString();
    } else {
      hEl.textContent = "—";
      hEl.style.color = "#8b97b3";
      hSub.textContent = "no list update for this algorithm";
    }

    /* ② access cost */
    var kEl = document.getElementById("kpiCost");
    var kSub = document.getElementById("kpiCostSub");
    if (c.logcost != null) {
      kEl.style.color = "";
      animateNumber(kEl, c.logcost, 2, "");
      kSub.textContent = "mean log₂(rank+1) · " + c.lin;
    } else {
      kEl.textContent = "—";
      kEl.style.color = "#8b97b3";
      kSub.textContent = "Baseline: no list update";
    }

    /* ③ compression */
    animateNumber(document.getElementById("kpiRatio"), c.ratio, 3, "");
    document.getElementById("kpiRatioSub").innerHTML =
      "compressed <b style='color:#e9eefb'>" + fmtMB(c.bytes) + " MB</b> · vs Baseline " +
      "<b style='color:" + (gain >= 0 ? "#34d399" : "#fb7185") + "'>" +
      (gain >= 0 ? "+" : "") + gain.toFixed(1) + "%</b>";

    /* ④ execution time */
    var tEl = document.getElementById("kpiTime");
    var tSub = document.getElementById("kpiTimeSub");
    animateNumber(tEl, c.time_s, 2, "");
    var ratioT = c.time_s / (base.time_s || 1);
    tSub.textContent = c.lin + " · " + c.alg +
      (ratioT >= 2 ? " · " + Math.round(ratioT) + "× slower than Baseline" : " · same order as Baseline");
  }

  /* ------------------------------ metric table ------------------------------ */
  var TBODY = document.querySelector("#metricTable tbody");
  var THS = Array.prototype.slice.call(document.querySelectorAll("#metricTable thead th[data-sort]"));

  function cell(v, fmt) { return v == null ? "<span class='dim'>—</span>" : fmt; }

  function renderTable() {
    var rows = D.configs.slice();
    var s = state.sort;
    rows.sort(function (a, b) {
      var va = a[s.key], vb = b[s.key];
      if (va == null && vb == null) return 0;
      if (va == null) return 1;
      if (vb == null) return -1;
      return (va - vb) * s.dir;
    });

    TBODY.innerHTML = rows.map(function (c) {
      var sel = (state.lin === c.lin && state.alg === c.alg) ? " class='sel'" : "";
      return "<tr data-lin=\"" + c.lin + "\" data-alg=\"" + c.alg + "\"" + sel + ">" +
        "<td><span class='dotchip' style='background:" + COLOR[c.lin] + "'></span>" + c.lin + "</td>" +
        "<td>" + c.alg + "</td>" +
        "<td class='num-col'>" + (c.ratio ? c.ratio.toFixed(4) + "×" : "<span class='dim'>—</span>") + "</td>" +
        "<td class='num-col' title='" + (c.bytes ? c.bytes.toLocaleString() + " bytes / " + Math.round(c.bytes / 1024).toLocaleString() + " KB" : "") + "'>" +
          cell(c.bytes, fmtMB(c.bytes || 0) + " MB") + "</td>" +
        "<td class='num-col'>" + (c.time_s != null
          ? (c.time_s < 0.001 ? (c.time_s * 1e6).toFixed(0) + " µs"
             : c.time_s < 1 ? (c.time_s * 1000).toFixed(0) + " ms"
             : c.time_s.toFixed(2) + " s")
          : "<span class='dim'>—</span>") + "</td>" +
        "<td class='num-col'>" + cell(c.logcost, c.logcost != null ? c.logcost.toFixed(2) : "") + "</td>" +
        "<td class='num-col'>" + cell(c.hit5, c.hit5 != null ? (c.hit5 * 100).toFixed(1) + "%" : "") + "</td>" +
        "<td class='num-col'>" + cell(c.hit10, c.hit10 != null ? (c.hit10 * 100).toFixed(1) + "%" : "") + "</td>" +
        "</tr>";
    }).join("");
  }

  function updateSortIndicators() {
    THS.forEach(function (th) {
      th.classList.remove("sorted-asc", "sorted-desc");
      if (th.getAttribute("data-sort") === state.sort.key) {
        th.classList.add(state.sort.dir === 1 ? "sorted-asc" : "sorted-desc");
      }
    });
  }

  THS.forEach(function (th) {
    th.addEventListener("click", function () {
      var key = th.getAttribute("data-sort");
      if (state.sort.key === key) state.sort.dir *= -1;
      else { state.sort.key = key; state.sort.dir = -1; }
      updateSortIndicators();
      renderTable();
    });
  });

  TBODY.addEventListener("click", function (e) {
    var tr = e.target.closest("tr");
    if (!tr) return;
    select(tr.getAttribute("data-lin"), tr.getAttribute("data-alg"));
  });

  /* ------------------------------ conclusion ------------------------------ */
  function pct(x) { return (x >= 0 ? "+" : "") + x.toFixed(2) + "%"; }

  function defaultConclusion() {
    var best = D.configs.filter(function (c) { return c.ratio; })
      .reduce(function (a, b) { return b.ratio > a.ratio ? b : a; });
    var base = BASE || best;
    var bsq = conf("BSQ", "MTF"), hil = conf("3D Hilbert", "MTF"), bip = conf("BIP", "MTF");
    var gain = (best.ratio / base.ratio - 1) * 100;
    var h0 = 16 / base.ratio;

    var items = [];
    items.push("<li><b>List update buys only " + gain.toFixed(1) + "% in ratio</b>: best " + best.lin + " × " + best.alg +
      " ratio <span class='hl'>" + best.ratio.toFixed(3) + "×</span> (" + fmtMB(best.bytes) + " MB), direct entropy coding <span class='hl'>" +
      base.ratio.toFixed(3) + "×</span>. Order-0 entropy is about <span class='hl'>" + h0.toFixed(1) +
      " / 16 bit</span>, so the headroom of pure symbol statistics is limited; list update can only squeeze a few more points out of it.</li>");

    if (hil && bsq) {
      var d = (hil.ratio / bsq.ratio - 1) * 100;
      var why = d < 0
        ? "Spectral ΔH is far above spatial ΔH here, so folding in a spectral axis whose values almost never repeat exactly breaks spatial continuity and lowers the hit rate."
        : "Spectral ΔH is below spatial ΔH here, so crossing a band is cheaper than crossing a pixel and the 3D curve also exploits spectral neighbourhoods and overtakes BSQ.";
      items.push("<li><b>3D locality is a " + (d < 0 ? "negative" : "positive") + " effect on this dataset</b>: 3D Hilbert ratio <span class='" +
        (d < 0 ? "warn" : "good") + "'>" + hil.ratio.toFixed(4) + "×</span>, BSQ <span class='hl'>" +
        bsq.ratio.toFixed(4) + "×</span> (" + pct(d) + "). " + why + "</li>");
    }
    if (bip && base) {
      var db = (bip.ratio / base.ratio - 1) * 100;
      items.push("<li><b>BIP " + (db < 0 ? "below Baseline" : "slightly above Baseline") + "</b>: <span class='" +
        (db < 0 ? "warn" : "good") + "'>" + bip.ratio.toFixed(4) + "×</span> vs " +
        base.ratio.toFixed(4) + "× (" + pct(db) + "). " +
        (db < 0 ? "Pixel interleaving puts adjacent symbols from bands of very different scale, which breaks locality."
                : "When the spectral penalty is negative (crossing a band is cheaper than crossing a pixel), interleaving no longer breaks locality and BIP benefits too.") + "</li>");
    }
    if (bsq) {
      items.push("<li><b>Locality</b>: BSQ top-5% hit rate <span class='good'>" + (bsq.hit5 * 100).toFixed(1) +
        "%</span>, top-10% " + (bsq.hit10 * 100).toFixed(1) + "%, mean list position " + bsq.rank.toLocaleString() +
        (bsq.hit5 > 0.9
          ? " — the hit rate is near saturation and the rank entropy is already close to the symbol entropy, so the remaining gain is small."
          : " — requests are still spread through the middle of the list, which is exactly why the gain is only " + ((bsq.ratio / base.ratio - 1) * 100).toFixed(1) + "%.") + "</li>");

      var speed = bsq.time_s / base.time_s;
      var bsqGain = (bsq.ratio / base.ratio - 1) * 100;
      items.push("<li><b>The Baseline is undervalued</b>: one histogram pass (" +
        (base.time_s < 1 ? (base.time_s * 1000).toFixed(0) + " ms" : base.time_s.toFixed(2) + " s") +
        ") already gives " + base.ratio.toFixed(3) + "×; " +
        (bsq.ratio < base.ratio
          ? "BSQ×MTF only reaches <span class='warn'>" + bsq.ratio.toFixed(4) + "×</span>, below the Baseline. "
          : "switching to BSQ×MTF costs <span class='hl'>" + Math.round(speed) + "×</span> the transform time for only " + bsqGain.toFixed(1) + "%. ") +
        "Note: both timings cover only symbol/index-stream generation; entropy coding is not included, so the end-to-end gap is smaller than this factor.</li>");
    }
    return "<ul>" + items.join("") + "</ul>";
  }

  function selectedConclusion(c) {
    var base = BASE || c;
    var gain = (c.ratio / base.ratio - 1) * 100;
    var parts = [];
    parts.push("<li><b>" + c.lin + " × " + c.alg + "</b>: " +
      "ratio <span class='hl'>" + c.ratio.toFixed(4) + "×</span>, " +
      "compressed <span class='hl'>" + fmtMB(c.bytes) + " MB</span> (raw " + fmtMB(D.meta.raw_bytes) + " MB), " +
      "vs direct entropy coding <span class='" + (gain >= 0 ? "good" : "warn") + "'>" + pct(gain) + "</span>.</li>");
    parts.push("<li>execution time <span class='hl'>" + c.time_s + " s</span>" +
      (c.time_s > 1 ? " (about " + Math.round(c.time_s / (base.time_s || 1)) + "× slower than Baseline)" : "") + "; " +
      (c.hit5 != null
        ? "top-5% hit rate <span class='good'>" + (c.hit5 * 100).toFixed(1) + "%</span>, mean list position <span class='hl'>" +
          c.rank.toLocaleString() + "</span>, mean log₂ access cost <span class='hl'>" + c.logcost + "</span>."
        : "no list metrics for this configuration (the Baseline does not update a list).") + "</li>");
    var vsBase = (c.ratio / base.ratio - 1) * 100;
    var relTxt = Math.abs(vsBase) < 0.005
      ? "it matches the Baseline to two decimals"
      : "it is " + (vsBase >= 0 ? "above" : "below") + " the Baseline by " + Math.abs(vsBase).toFixed(2) + "%";
    if (c.lin === "3D Hilbert") {
      parts.push("<li>Note: the 3D curve folds the spectral axis into the traversal; here " + relTxt + ".</li>");
    } else if (c.lin === "BIP") {
      parts.push("<li>Note: BIP places adjacent symbols from different bands; here " + relTxt + ".</li>");
    } else if (c.lin === "BSQ") {
      parts.push("<li>Note: BSQ preserves spatial continuity; here " + relTxt + ".</li>");
    }
    return "<ul>" + parts.join("") + "</ul>";
  }

  function updateConclusion() {
    var body = document.getElementById("conclusionBody");
    var chip = document.getElementById("selChip");
    var c = state.lin && state.alg ? conf(state.lin, state.alg) : null;
    if (c) {
      chip.className = "chip";
      chip.textContent = state.lin + " × " + state.alg + " ×";
      body.innerHTML = selectedConclusion(c);
    } else if (state.lin) {
      chip.className = "chip";
      chip.textContent = state.lin + " ×";
      body.innerHTML = defaultConclusion();
    } else {
      chip.className = "chip empty";
      chip.textContent = "no selection · global conclusion";
      body.innerHTML = defaultConclusion();
    }
    body.classList.remove("flash");
    void body.offsetWidth;
    body.classList.add("flash");
  }

  /* ------------------------------ render / select ------------------------------ */
  function render(force) {
    var mergeOpt = force ? { notMerge: true } : { notMerge: false, lazyUpdate: false };
    c1.setOption(opt1(), mergeOpt);
    c2.setOption(opt2(), mergeOpt);
    c3.setOption(opt3(), mergeOpt);
    c4.setOption(opt4(), mergeOpt);

    document.querySelectorAll("[data-card]").forEach(function (el) {
      var which = el.getAttribute("data-card");
      var on = false;
      if (which === "1" || which === "2") on = !!(state.lin && state.alg);
      if (which === "3" || which === "4") on = !!state.lin;
      el.classList.toggle("active", on);
    });

    updateKPI();
    updateConclusion();
    renderTable();
  }

  function flashKPI() {
    ["kpi-hit", "kpi-cost", "kpi-ratio", "kpi-time"].forEach(function (id) {
      var el = document.getElementById(id);
      el.classList.remove("flash");
      void el.offsetWidth;
      el.classList.add("flash");
    });
  }

  function select(lin, alg) {
    if (state.lin === lin) {
      if (!alg || state.alg === alg) { state.lin = null; state.alg = null; }
      else { state.alg = alg; }
    } else {
      state.lin = lin; state.alg = alg || null;
    }
    flashKPI();
    render();
  }

  function reset() {
    if (!state.lin && !state.alg) return;
    state.lin = null; state.alg = null;
    render();
  }

  /* ------------------------------ events ------------------------------ */
  c1.on("click", function (p) { select(p.seriesName, ALGS[p.dataIndex]); });
  c2.on("click", function (p) { if (p.data && p.data.lin) select(p.data.lin, p.data.alg); });
  c3.on("click", function (p) { select(p.seriesName, null); });
  c4.on("click", function (p) { select(p.seriesName, null); });

  [c1, c2, c3, c4].forEach(function (ch) {
    ch.getZr().on("click", function (e) { if (!e.target) reset(); });
  });

  document.getElementById("resetBtn").addEventListener("click", reset);
  document.getElementById("selChip").addEventListener("click", reset);

  document.querySelectorAll("#ySeg button").forEach(function (b) {
    b.addEventListener("click", function () {
      var y = b.getAttribute("data-y");
      if (state.yMetric === y) return;
      state.yMetric = y;
      document.querySelectorAll("#ySeg button").forEach(function (x) {
        x.classList.toggle("on", x === b);
      });
      c2.setOption(opt2(), { notMerge: true });
    });
  });

  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") reset();
  });

  window.addEventListener("resize", function () {
    c1.resize(); c2.resize(); c3.resize(); c4.resize();
  });

  /* ------------------------------ boot ------------------------------ */
  function buildTabs() {
    var box = document.getElementById("dsTabs");
    if (!box) return;
    box.innerHTML = DS_KEYS.map(function (k) {
      var d = ROOT.datasets[k];
      return "<button class='ds-tab" + (k === activeKey ? " on" : "") + "' data-key='" + k + "'>" +
        d.short + "<span class='ds-sub'>" + d.meta.scenes + " cube · " + d.meta.bands + " bands</span></button>";
    }).join("");
    Array.prototype.forEach.call(box.querySelectorAll("button"), function (b) {
      b.addEventListener("click", function () { switchDataset(b.getAttribute("data-key")); });
    });
  }

  function updateDatasetChrome() {
    document.getElementById("statusText").textContent = "measured · " + D.meta.note;
    document.getElementById("statusPill").classList.add("measured");
    document.getElementById("subtitle").textContent =
      "EECS 6111 · " + D.label + " · " + D.meta.scenes + " cubes × " + LINS.length +
      " linearisations × " + ALGS.length + " algorithms · " + (D.meta.symbols / 1e6).toFixed(1) + "M symbols/cube";

    var hint1 = document.querySelector('[data-card="1"] .hint');
    if (hint1 && BASE) {
      hint1.textContent = "dashed = Baseline " + BASE.ratio.toFixed(3) + "× · click a bar to filter";
    }

    var bsqMTF = conf("BSQ", "MTF"), hilMTF = conf("3D Hilbert", "MTF");
    var tsC = conf("BSQ", "Timestamp");
    var evTs = document.getElementById("evTs");
  if (evTs && bsqMTF && tsC) {
    evTs.innerHTML = "Measured: on " + D.meta.scenes + " cubes the two streams differ at ≈99.5% of the positions; " +
      "mean rank <em>" + tsC.rank.toLocaleString() + "</em> vs <em>" + bsqMTF.rank.toLocaleString() +
      "</em> and ratio <em>" + tsC.ratio.toFixed(4) + "×</em> vs <em>" + bsqMTF.ratio.toFixed(4) + "×</em> (BSQ).";
  }
  var evBase = document.getElementById("evBase");
    if (evBase) {
      evBase.innerHTML = "Measured: on scene01 the global H₀ = <em>14.11 bit</em> and the per-band mean is <em>13.62 bit</em> (0.49 bit ≈ 3.5%); averaged over the 8 mosaic scenes: 14.08 vs 13.38 bit (≈4.9%).<br>Also, the Baseline timing covers only the histogram and the MTF timing only rank generation; neither includes entropy coding, so the end-to-end gap is smaller than the factor shown.";
    }
    var evHil = document.getElementById("evHil");
    if (evHil && hilMTF && bsqMTF) {
      var dropH = (hilMTF.ratio / bsqMTF.ratio - 1) * 100;
      evHil.innerHTML = "On this dataset: 3D Hilbert <em>" + hilMTF.ratio.toFixed(4) +
        "×</em> vs BSQ <em>" + bsqMTF.ratio.toFixed(4) + "×</em> (" + dropH.toFixed(1) +
        "%). The larger the spectral penalty (spectral ΔH − spatial ΔH), the more likely 3D Hilbert loses; a negative penalty flips it positive (see Pavia).";
    }
  }

  function switchDataset(key) {
    if (key === activeKey || !ROOT.datasets[key]) return;
    activeKey = key;
    D = ROOT.datasets[key];
    rebuildIndex();
    state.lin = null;
    state.alg = null;
    Array.prototype.forEach.call(document.querySelectorAll(".ds-tab"), function (b) {
      b.classList.toggle("on", b.getAttribute("data-key") === key);
    });
    updateDatasetChrome();
    render(true);
  }

  buildTabs();
  updateDatasetChrome();

  if (/[?&]y=cost/.test(location.search)) {
    state.yMetric = "cost";
    document.querySelectorAll("#ySeg button").forEach(function (x) {
      x.classList.toggle("on", x.getAttribute("data-y") === "cost");
    });
  }

  updateSortIndicators();

  /* deep links such as #BSQ|MTF */
  (function initFromHash() {
    var raw = decodeURIComponent((location.hash || "").replace(/^#/, ""));
    if (!raw) return;
    var m = raw.split("|");
    if (m[0] && LINS.indexOf(m[0]) >= 0) {
      state.lin = m[0];
      if (m[1] && ALGS.indexOf(m[1]) >= 0) state.alg = m[1];
    }
  })();

  render();
})();















