// Timeline (3400 BCE → today) + drill-down calendar (centuries/decades/years/months)
// in multiple calendar systems, via the Intl API. Exact dates come from ICU; the
// timeline strip itself uses mean year lengths, which is accurate at century scale.
const TimeCal = (() => {
  const DAY = 86400000;
  const PX_PER_CENTURY = 150;

  const CALS = [
    { id: "gregory", key: "calGregory", meanYear: 365.2425 },
    { id: "islamic-umalqura", key: "calIslamic", meanYear: 354.36708 },
    { id: "persian", key: "calPersian", meanYear: 365.2422 },
    { id: "hebrew", key: "calHebrew", meanYear: 365.2468 },
    { id: "buddhist", key: "calBuddhist", meanYear: 365.2425 },
    { id: "indian", key: "calIndian", meanYear: 365.2425 },
    { id: "ethiopic", key: "calEthiopic", meanYear: 365.25 },
    { id: "coptic", key: "calCoptic", meanYear: 365.25 },
  ];
  const byId = Object.fromEntries(CALS.map((c) => [c.id, c]));

  // Default calendar implied by the chosen site language.
  const LANG_CAL = {
    fa: "persian", ps: "persian",
    ar: "islamic-umalqura", ur: "islamic-umalqura", sd: "islamic-umalqura",
    ckb: "islamic-umalqura", ks: "islamic-umalqura", dv: "islamic-umalqura",
    bal: "islamic-umalqura",
    he: "hebrew", yi: "hebrew",
    am: "ethiopic", ti: "ethiopic",
    th: "buddhist", lo: "buddhist", km: "buddhist",
  };

  const NEG_ERAS = new Set(["BC", "BCE", "B", "BH", "ERA0"]);
  // 3400 BCE, noon UTC (astronomical year -3399)
  const START = (() => { const d = new Date(0); d.setUTCFullYear(-3399, 0, 1); return d.getTime() + DAY / 2; })();
  let NOW = Date.now(); // refreshed when the home page is shown again

  // Locale actually used for month/weekday names and digits: the site language
  // when the browser has date data for it, else "en" — this avoids silently
  // falling back to the browser's own default locale (e.g. Italian) for the
  // ~100 languages without ICU calendar data.
  let dispLocale = "en";
  let cal = CALS[0];
  let state = { level: "month", Y: 0, M: 0 };
  let els = null;
  const parsers = {};
  const fmtCache = {};

  function t(key) {
    const lang = document.documentElement.lang;
    return (I18N[lang] && I18N[lang][key]) || I18N.en[key] || key;
  }

  function parser(c) {
    return (parsers[c.id] ||= new Intl.DateTimeFormat("en-u-ca-" + c.id + "-nu-latn", {
      era: "short", year: "numeric", month: "numeric", day: "numeric", timeZone: "UTC",
    }));
  }

  // Calendar fields of a timestamp; y is the signed year (era-aware).
  function fields(ts, c = cal) {
    const o = {};
    for (const p of parser(c).formatToParts(ts)) {
      if (p.type === "era") o.era = p.value;
      else if (p.type === "year") o.year = parseInt(p.value, 10);
      // month can be a name (e.g. Hebrew "Av"), so compare it as a string
      else if (p.type === "month") o.month = p.value;
      else if (p.type === "day") o.day = parseInt(p.value, 10);
    }
    // Years before a calendar's own era, as signed numbers (1 before = 0).
    if (c.id === "ethiopic" && o.era === "AA") o.y = o.year - 5500; // Amete Alem, counted from the Creation
    else if (c.id === "coptic" && o.era !== "AM") o.y = 1 - o.year;
    else o.y = NEG_ERAS.has(o.era) ? 1 - o.year : o.year;
    return o;
  }

  // Resolve the best display locale for `lang`: itself if the browser has date
  // data for it, otherwise "en" (consistent) rather than the browser default.
  function resolveDispLocale(lang) {
    try {
      const base = lang.split("-")[0];
      const got = new Intl.DateTimeFormat(lang, { month: "long" }).resolvedOptions().locale;
      return got.split("-")[0] === base ? lang : "en";
    } catch (e) {
      return "en";
    }
  }

  function fmt(opts) {
    const key = dispLocale + "|" + cal.id + "|" + JSON.stringify(opts);
    return (fmtCache[key] ||= new Intl.DateTimeFormat(dispLocale + "-u-ca-" + cal.id, { timeZone: "UTC", ...opts }));
  }

  function nf() {
    const key = "nf|" + dispLocale;
    return (fmtCache[key] ||= new Intl.NumberFormat(dispLocale, { useGrouping: false }));
  }

  // First day (noon UTC) of calendar year Y, or null if the calendar can't resolve it.
  function yearStart(Y, c = cal) {
    try {
      if (c.id === "gregory") {
        const d = new Date(0); d.setUTCFullYear(Y, 0, 1); return d.getTime() + DAY / 2;
      }
      const curY = fields(NOW, c).y;
      let lo = NOW - (curY - Y + 2) * c.meanYear * DAY;
      let hi = NOW - (curY - Y - 2) * c.meanYear * DAY;
      let guard = 0;
      while (fields(lo, c).y >= Y && guard++ < 12) lo -= 400 * DAY;
      while (fields(hi, c).y < Y && guard++ < 12) hi += 400 * DAY;
      if (guard >= 12) return null;
      // binary search on whole days for the first day with signed year >= Y
      let dLo = Math.floor((lo - START) / DAY), dHi = Math.ceil((hi - START) / DAY);
      const at = (d) => START + d * DAY;
      while (dLo < dHi) {
        const mid = (dLo + dHi) >> 1;
        if (fields(at(mid), c).y < Y) dLo = mid + 1; else dHi = mid;
      }
      const res = at(dLo);
      return fields(res, c).y === Y ? res : null;
    } catch (e) {
      return null;
    }
  }

  // Months of calendar year Y: [{t, days, month}] or null → caller falls back to approx.
  function monthsOf(Y) {
    const s = yearStart(Y), e = yearStart(Y + 1);
    if (s == null || e == null || !(e > s) || e - s > 500 * DAY) return null;
    const ms = [];
    let ts = s, guard = 0;
    while (ts < e - DAY / 2 && guard++ < 20) {
      const f0 = fields(ts);
      let n = ts + 25 * DAY;
      while (n < e && fields(n).month === f0.month) n += DAY;
      if (n > e) n = e;
      ms.push({ t: ts, days: Math.round((n - ts) / DAY), month: f0.month });
      ts = n;
    }
    return ms.length ? ms : null;
  }

  // Approximate months for years the calendar engine can't resolve (deep past):
  // names borrowed from the current year, positions from mean year length.
  function monthsApprox(Y) {
    const curY = fields(NOW).y;
    const ref = monthsOf(curY) || [];
    const n = ref.length || 12;
    const t0 = NOW - (curY - Y) * cal.meanYear * DAY;
    const step = (cal.meanYear * DAY) / n;
    const ms = [];
    for (let i = 0; i < n; i++) {
      ms.push({ t: t0 + i * step, days: Math.round(cal.meanYear / n), month: i + 1, nameT: ref[i] ? ref[i].t : null, approx: true });
    }
    return ms;
  }

  function yearLabel(Y) {
    if (cal.id === "coptic" && Y < 1) return nf().format(Y); // no name for the era before
    const s = yearStart(Y);
    if (s != null) return fmt(Y < 1 ? { year: "numeric", era: "short" } : { year: "numeric" }).format(s);
    return nf().format(Y);
  }

  // "501–402 BC", "1200–1299": a span of years. Before the common era the
  // Gregorian years are counted backwards, with the era named.
  function rangeLabel(a, b) {
    if (cal.id !== "gregory" || a >= 1) return nf().format(a) + "–" + nf().format(b);
    const f = fmt({ year: "numeric", era: "short" });
    try { return f.formatRange(yearStart(a), yearStart(b)); } catch (e) { return f.format(yearStart(a)) + "–" + f.format(yearStart(b)); }
  }

  // The label at the start of a century on the strip: "500 BC", "1", "1200".
  function centuryLabel(c) {
    if (cal.id !== "gregory" || c > 0) return nf().format(c);
    if (c === 0) return nf().format(1);
    return fmt({ year: "numeric", era: "short" }).format(yearStart(c + 1));
  }

  function monthName(m) {
    return fmt({ month: "long" }).format(m.approx && m.nameT != null ? m.nameT : m.t);
  }

  // ---------- timeline strip ----------

  function model() {
    const curY = fields(NOW).y + 0.5;
    const total = (NOW - START) / DAY / cal.meanYear;
    return { startY: curY - total, endY: curY };
  }

  function pos(Y, m) {
    const c0 = Math.floor(m.startY / 100) * 100;
    return ((Y - c0) / 100) * PX_PER_CENTURY;
  }

  function renderStrip() {
    const m = model();
    const c0 = Math.floor(m.startY / 100) * 100;
    els.track.textContent = "";
    if (els.age) els.track.appendChild(els.age);
    for (let c = c0; c < m.endY; c += 100) {
      const cell = document.createElement("div");
      cell.className = "tl-cent";
      const w = Math.min(100, m.endY - c) / 100 * PX_PER_CENTURY;
      cell.style.width = w + "px";
      const lbl = document.createElement("span");
      lbl.className = "lbl";
      lbl.textContent = centuryLabel(c);
      cell.appendChild(lbl);
      els.track.appendChild(cell);
    }
    els.track.appendChild(els.today);
    els.track.appendChild(els.marker);
    els.today.style.insetInlineStart = pos(m.endY, m) - 1 + "px";
    placeAge();
    updateMarker();
  }

  // ---------- an age from the timeline viewer (js/ages.js) ----------

  // Historical year (−800 = 800 BC, no year 0) → timestamp of its first day,
  // or for `end` its last. null = today.
  function yearTime(h, end) {
    if (h == null) return NOW;
    const d = new Date(0);
    d.setUTCFullYear((h < 0 ? h + 1 : h) + (end ? 1 : 0), 0, 1);
    return Math.min(NOW, d.getTime() - (end ? DAY / 2 : -DAY / 2));
  }

  // Years of the calendar in use, with a fraction: good to a year or so.
  function yearsAt(ts) {
    return model().endY - (NOW - ts) / DAY / cal.meanYear;
  }

  // "1492–1610", "800–52 BC", "1945–": an age's years in the calendar in use
  // (years before that calendar begins are given in the common era).
  function ageLabel(from, to) {
    const inCal = cal.id === "gregory" || fields(yearTime(from)).y < 1 ? "gregory" : cal.id;
    const one = (h) => {
      const f = new Intl.DateTimeFormat(dispLocale + "-u-ca-" + inCal, {
        year: "numeric", timeZone: "UTC", ...(h < 0 || inCal !== "gregory" || from < 0 ? { era: "short" } : {}),
      });
      return [f, yearTime(h) + DAY];
    };
    const [f, a] = one(from);
    if (to == null) return f.format(a) + " –";
    const [, b] = one(to);
    if (from === to) return f.format(a);
    try { return f.formatRange(a, b); } catch (e) { return f.format(a) + " – " + f.format(b); }
  }

  let shownAge = null;
  function placeAge() {
    if (!shownAge) return;
    const m = model();
    const a = Math.max(yearsAt(yearTime(shownAge.from)), Math.floor(m.startY / 100) * 100);
    const b = yearsAt(yearTime(shownAge.to, true));
    els.age.style.insetInlineStart = pos(a, m) + "px";
    els.age.style.width = Math.max(3, pos(b, m) - pos(a, m)) + "px";
  }

  // Mark an age on the strip and open the calendar where it begins.
  function showAge(age) {
    if (els.age) els.age.remove();
    shownAge = age;
    els.age = document.createElement("div");
    els.age.className = "tl-age";
    const name = document.createElement("span");
    name.textContent = age.name;
    if (age.lang) name.lang = age.lang;
    name.dir = "auto";
    els.age.appendChild(name);
    els.age.title = age.name + ", " + ageLabel(age.from, age.to);
    els.track.prepend(els.age);
    placeAge();
    setState({ level: "century", Y: Math.floor(yearsAt(yearTime(age.from)) + 0.01) });
    const width = parseFloat(els.age.style.width), box = els.track.parentElement;
    const x = parseFloat(els.age.style.insetInlineStart);
    scrollStrip(width < box.clientWidth - 40 ? x + width / 2 : x + box.clientWidth / 2 - 20);
  }

  function clearAge() {
    if (els.age) els.age.remove();
    els.age = shownAge = null;
  }

  function updateMarker() {
    const m = model();
    const Y = Math.min(Math.max(state.Y + 0.5, m.startY), m.endY);
    els.marker.style.insetInlineStart = pos(Y, m) - 1 + "px";
  }

  function stripClick(ev) {
    const rect = els.track.getBoundingClientRect();
    const m = model();
    const rtl = document.documentElement.dir === "rtl";
    const x = rtl ? rect.right - ev.clientX : ev.clientX - rect.left;
    const c0 = Math.floor(m.startY / 100) * 100;
    let Y = Math.round(c0 + (x / PX_PER_CENTURY) * 100);
    Y = Math.min(Math.max(Y, Math.ceil(m.startY)), Math.floor(m.endY));
    setState({ level: "year", Y });
  }

  // Centre the timeline on today by setting the strip's own scroll position
  // (scrollIntoView would also scroll the page). While the timeline is hidden
  // it has no width, so remember the request and retry when it's shown.
  let pendingScroll = false;
  function scrollToToday() {
    const box = els.track.parentElement;
    if (!box.clientWidth) { pendingScroll = true; return; }
    pendingScroll = false;
    scrollStrip(parseFloat(els.today.style.insetInlineStart) || 0);
  }

  // Bring a point of the strip (px from its start) to the middle.
  function scrollStrip(x) {
    const box = els.track.parentElement;
    const target = Math.max(0, x - box.clientWidth / 2);
    // In RTL the strip starts at the right and scrollLeft runs negative.
    box.scrollLeft = document.documentElement.dir === "rtl" ? -target : target;
  }

  // Called when the home view becomes visible.
  function onShow() {
    if (new Date(NOW).toDateString() !== new Date().toDateString()) {
      // The page stayed open past midnight.
      NOW = Date.now();
      renderStrip();
    }
    render(); // the first day of the week may have been changed in the account
    if (pendingScroll) scrollToToday();
  }

  // First day of the week, chosen in the account: Monday (1) or Sunday (7).
  function firstDayOfWeek() {
    const u = window.M && M.user();
    return u && u.weekStart === "sunday" ? 7 : 1;
  }

  // Monday's and Sunday's names in the visitor's language.
  function weekdayName(which) {
    return new Intl.DateTimeFormat(dispLocale, { weekday: "long", timeZone: "UTC" })
      .format(Date.UTC(2024, 0, which === "sunday" ? 7 : 1, 12));
  }

  // ---------- calendar grid ----------

  function clampY(Y) {
    const m = model();
    return Math.min(Math.max(Y, Math.ceil(m.startY)), fields(NOW).y);
  }

  function setState(patch) {
    state = { ...state, ...patch };
    state.Y = clampY(state.Y);
    render();
  }

  function cell(label, cls, onClick) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "cell" + (cls ? " " + cls : "");
    b.textContent = label;
    if (onClick) b.addEventListener("click", onClick);
    return b;
  }

  function render() {
    const grid = els.grid;
    grid.textContent = "";
    grid.classList.remove("days");
    const curF = fields(NOW);
    let title = "";

    if (state.level === "millennium") {
      const m0 = Math.floor(state.Y / 1000) * 1000;
      title = rangeLabel(m0, m0 + 999);
      for (let c = m0; c < m0 + 1000; c += 100) {
        const isNow = curF.y >= c && curF.y < c + 100;
        grid.appendChild(cell(rangeLabel(c, c + 99), isNow ? "now" : "", () => setState({ level: "century", Y: c })));
      }
    } else if (state.level === "century") {
      const c0 = Math.floor(state.Y / 100) * 100;
      title = rangeLabel(c0, c0 + 99);
      for (let d = c0; d < c0 + 100; d += 10) {
        const isNow = curF.y >= d && curF.y < d + 10;
        grid.appendChild(cell(rangeLabel(d, d + 9), isNow ? "now" : "", () => setState({ level: "decade", Y: d })));
      }
    } else if (state.level === "decade") {
      const d0 = Math.floor(state.Y / 10) * 10;
      title = rangeLabel(d0, d0 + 9);
      for (let y = d0; y < d0 + 10; y++) {
        grid.appendChild(cell(yearLabel(y), y === curF.y ? "now" : "", () => setState({ level: "year", Y: y })));
      }
    } else if (state.level === "year") {
      const ms = monthsOf(state.Y) || monthsApprox(state.Y);
      const approx = ms[0] && ms[0].approx;
      title = (approx ? "≈ " : "") + yearLabel(state.Y);
      ms.forEach((m, i) => {
        const isNow = state.Y === curF.y && !approx && m.month === curF.month;
        grid.appendChild(cell(monthName(m), isNow ? "now" : "", () => setState({ level: "month", M: i })));
      });
    } else {
      const ms = monthsOf(state.Y) || monthsApprox(state.Y);
      const M = Math.min(state.M, ms.length - 1);
      const m = ms[M];
      const approx = m.approx;
      title = (approx ? "≈ " : "") + monthName(m) + " " + yearLabel(state.Y);
      grid.classList.add("days");

      const firstDay = firstDayOfWeek();

      const wdFmt = fmt({ weekday: "narrow" });
      const monday = Date.UTC(2024, 0, 1) + DAY / 2; // a known Monday
      for (let i = 0; i < 7; i++) {
        const span = document.createElement("span");
        span.className = "dow";
        span.textContent = wdFmt.format(monday + ((firstDay - 1 + i) % 7) * DAY);
        grid.appendChild(span);
      }

      const startWd = ((new Date(m.t).getUTCDay() + 6) % 7) + 1; // Mon=1..Sun=7
      const blanks = (startWd - firstDay + 7) % 7;
      for (let i = 0; i < blanks; i++) grid.appendChild(cell("", "blank daycell"));
      for (let d = 1; d <= m.days; d++) {
        const ts = m.t + (d - 1) * DAY;
        const isToday = !approx && state.Y === curF.y && m.month === curF.month && d === curF.day;
        grid.appendChild(cell(nf().format(d), "daycell" + (isToday ? " now" : "")));
      }
    }

    els.title.textContent = title;
    for (const b of els.levelBtns) b.classList.toggle("active", b.dataset.level === state.level);
    updateMarker();
  }

  function navigate(dir) {
    if (state.level === "millennium") setState({ Y: state.Y + dir * 1000 });
    else if (state.level === "century") setState({ Y: state.Y + dir * 100 });
    else if (state.level === "decade") setState({ Y: state.Y + dir * 10 });
    else if (state.level === "year") setState({ Y: state.Y + dir });
    else {
      const ms = monthsOf(state.Y) || monthsApprox(state.Y);
      let M = Math.min(state.M, ms.length - 1) + dir;
      if (M < 0) {
        const prev = monthsOf(state.Y - 1) || monthsApprox(state.Y - 1);
        setState({ Y: state.Y - 1, M: prev.length - 1 });
      } else if (M >= ms.length) {
        setState({ Y: state.Y + 1, M: 0 });
      } else {
        setState({ M });
      }
    }
  }

  function goToday() {
    clearAge();
    const f = fields(NOW);
    const ms = monthsOf(f.y);
    let M = 0;
    if (ms) M = Math.max(0, ms.findIndex((m) => m.month === f.month));
    setState({ level: "month", Y: f.y, M });
    scrollToToday();
  }

  function setCalendar(id, keepTime) {
    const prev = cal;
    cal = byId[id] || CALS[0];
    els.select.value = cal.id;
    if (keepTime) {
      // keep looking at the same point in time, renumbered in the new calendar
      const ts = yearStart(state.Y, prev);
      state.Y = ts != null ? fields(ts).y : fields(NOW).y;
    }
    renderStrip();
    render();
  }

  function setLanguage(lang) {
    clearAge(); // the ages belong to the language
    dispLocale = resolveDispLocale(lang);
    for (const k in fmtCache) delete fmtCache[k];
    cal = byId[LANG_CAL[lang] || "gregory"];
    els.select.value = cal.id;
    const f = fields(NOW);
    const ms = monthsOf(f.y);
    state = { level: "month", Y: f.y, M: ms ? Math.max(0, ms.findIndex((m) => m.month === f.month)) : 0 };
    renderStrip();
    render();
    scrollToToday();
  }

  function init() {
    els = {
      track: document.getElementById("tl-track"),
      marker: document.createElement("div"),
      today: document.createElement("div"),
      grid: document.getElementById("cal-grid"),
      title: document.getElementById("cal-title"),
      select: document.getElementById("cal-system"),
      levelBtns: [...document.querySelectorAll(".cal-levels [data-level]")],
    };
    els.marker.className = "tl-marker";
    els.today.className = "tl-today";
    els.track.addEventListener("click", stripClick);
    els.select.addEventListener("change", () => setCalendar(els.select.value, true));
    document.getElementById("cal-prev").addEventListener("click", () => navigate(-1));
    document.getElementById("cal-next").addEventListener("click", () => navigate(1));
    document.getElementById("cal-today").addEventListener("click", goToday);
    for (const b of els.levelBtns) {
      b.addEventListener("click", () => {
        const level = b.dataset.level;
        const patch = { level };
        if (level === "month") {
          const f = fields(NOW);
          if (state.Y === f.y) {
            const ms = monthsOf(f.y);
            patch.M = ms ? Math.max(0, ms.findIndex((m) => m.month === f.month)) : 0;
          } else patch.M = 0;
        }
        setState(patch);
      });
    }
  }

  init();
  return { setLanguage, onShow, weekdayName, ageLabel, yearTime, yearsAt, model, centuryLabel, showAge };
})();
window.TimeCal = TimeCal;
