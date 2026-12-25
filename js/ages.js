// The timeline viewer: the ages (Renaissance, Siècle des Lumières, 江戸時代 …)
// of the culture that goes with the chosen interface language, drawn on a
// large timeline and listed below it, with a search. Opened from the home
// page; "Show in calendar" marks an age on the small timeline there.
// The ages are in data/ages.json, by language.
const Ages = (() => {
  const { t, el } = M;
  const $ = (id) => document.getElementById(id);
  const ZOOMS = [40, 70, 120, 200, 340, 580, 1000]; // px per century
  const ROW = 34, HEAD = 26;

  const dialog = $("ages");
  const box = $("ages-scroll");
  const track = $("ages-track");
  const search = $("ages-search");
  let ages = [];      // [{ name, from, to, lang, band, card }]
  let names = "en";   // language the names are written in
  let loaded = null;  // interface language the viewer was built for
  let zoom = 2;
  let chosen = null;

  const rtl = () => document.documentElement.dir === "rtl";
  const fold = (s) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

  // px from the start of the track for a point in calendar years
  const start = () => Math.floor(TimeCal.model().startY / 100) * 100;
  const at = (y) => ((y - start()) / 100) * ZOOMS[zoom];

  async function load() {
    const lang = M.lang();
    const all = await M.getData("data/ages.json");
    const mine = all[lang] || all[lang.split("-")[0]] || all.en;
    names = mine.names;
    ages = mine.ages.map(([name, from, to]) => ({ name, from, to, lang: names }));
    loaded = lang;
    chosen = null;
  }

  function nameSpan(age, cls) {
    const s = el("span", cls, age.name);
    s.lang = age.lang;
    s.dir = "auto";
    return s;
  }

  // Overlapping ages (the Belle Époque within the Third Republic …) go on
  // separate rows: each takes the first row that is free where it begins.
  function draw() {
    const m = TimeCal.model();
    const rows = [];
    track.textContent = "";
    for (let c = start(); c < m.endY; c += 100) {
      const tick = el("div", "ages-tick", ZOOMS[zoom] < 60 && Math.round(c / 100) % 2 ? "" : TimeCal.centuryLabel(c));
      tick.style.insetInlineStart = at(c) + "px";
      track.appendChild(tick);
    }
    for (const age of ages) {
      const a = Math.max(0, at(TimeCal.yearsAt(TimeCal.yearTime(age.from))));
      const b = Math.max(a + 6, at(TimeCal.yearsAt(TimeCal.yearTime(age.to, true))));
      let row = rows.findIndex((end) => end <= a + 0.5);
      if (row < 0) row = rows.push(0) - 1;
      rows[row] = b;
      const band = el("button", "ages-band");
      band.type = "button";
      band.tabIndex = -1; // the list below is the way through with the keyboard
      band.style.insetInlineStart = a + "px";
      band.style.width = b - a - 2 + "px";
      band.style.top = HEAD + 8 + row * ROW + "px";
      band.title = age.name + ", " + TimeCal.ageLabel(age.from, age.to);
      if (b - a > 26) band.appendChild(nameSpan(age));
      band.addEventListener("click", () => choose(age, false));
      age.band = band;
      age.x = [a, b];
      track.appendChild(band);
    }
    const today = el("div", "ages-today");
    today.style.insetInlineStart = at(m.endY) - 2 + "px";
    track.appendChild(today);
    track.style.width = at(m.endY) + "px";
    track.style.height = HEAD + 16 + rows.length * ROW + "px";
    $("ages-out").disabled = zoom === 0;
    $("ages-in").disabled = zoom === ZOOMS.length - 1;
    mark();
  }

  function list() {
    const ul = $("ages-list");
    ul.textContent = "";
    for (const age of ages) {
      const li = el("li");
      const b = el("button", "ages-card");
      b.type = "button";
      b.appendChild(nameSpan(age, "ages-name"));
      b.appendChild(el("span", "ages-years", TimeCal.ageLabel(age.from, age.to)));
      b.addEventListener("click", () => choose(age, true));
      li.appendChild(b);
      ul.appendChild(li);
      age.card = b;
      age.item = li;
    }
  }

  function mark() {
    for (const a of ages) {
      a.band.classList.toggle("chosen", a === chosen);
      if (a.card) a.card.setAttribute("aria-pressed", String(a === chosen));
    }
    $("ages-detail").hidden = !chosen;
    if (!chosen) return;
    const n = $("ages-chosen");
    n.textContent = "";
    n.append(nameSpan(chosen, "ages-name"), el("span", "ages-years", TimeCal.ageLabel(chosen.from, chosen.to)));
    filter();
  }

  function choose(age, move) {
    chosen = age;
    mark();
    if (move) centre(age.x);
  }

  // Scroll the timeline so that a stretch of it is in the middle (or, if it
  // is wider than the window, starts at its edge).
  function centre([a, b]) {
    const w = box.clientWidth;
    const x = Math.max(0, b - a < w - 40 ? (a + b) / 2 - w / 2 : a - 20);
    box.scrollTo({ left: rtl() ? -x : x, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  }

  // Keep the middle of the view where it is while zooming.
  function setZoom(z) {
    z = Math.max(0, Math.min(ZOOMS.length - 1, z));
    if (z === zoom) return;
    const mid = Math.abs(box.scrollLeft) + box.clientWidth / 2;
    const k = ZOOMS[z] / ZOOMS[zoom];
    zoom = z;
    draw();
    const x = Math.max(0, mid * k - box.clientWidth / 2);
    box.scrollLeft = rtl() ? -x : x;
  }

  function filter() {
    // Digits typed on an Arabic, Persian or Indian keyboard count as well.
    const q = fold(search.value.trim()).replace(/\p{Nd}/gu, (d) => {
      const c = d.codePointAt(0);
      for (const zero of [0x660, 0x6f0, 0x966, 0x9e6]) if (c >= zero && c < zero + 10) return String(c - zero);
      return d;
    });
    // A year of the calendar in use finds the ages it falls in: "1500", "-44".
    const year = /^-?\d{1,4}$/.test(q) ? Number(q) : null;
    const inYear = (a) => Math.floor(TimeCal.yearsAt(TimeCal.yearTime(a.from)) + 0.01) <= year &&
      year <= Math.floor(TimeCal.yearsAt(TimeCal.yearTime(a.to, true)));
    let n = 0;
    for (const a of ages) {
      const hit = !q || fold(a.name).includes(q) ||
        (year !== null && inYear(a));
      a.item.hidden = !hit;
      a.band.classList.toggle("dim", !hit);
      if (hit) n++;
    }
    $("ages-none").hidden = n > 0;
  }

  async function open() {
    try {
      if (loaded !== M.lang()) await load();
    } catch (e) {
      console.error(e);
      M.toast(t("loadFailed"));
      return;
    }
    search.value = "";
    const l = LANGUAGES.find((x) => x.c === M.lang());
    $("ages-of").textContent = l ? l.n : "";
    dialog.showModal();
    draw();
    list();
    mark();
    filter();
    // Begin at the present, or at the age chosen last.
    if (chosen) centre(chosen.x);
    else box.scrollLeft = (rtl() ? -1 : 1) * box.scrollWidth;
  }

  $("ages-btn").addEventListener("click", open);
  $("ages-close").addEventListener("click", () => dialog.close());
  $("ages-in").addEventListener("click", () => setZoom(zoom + 1));
  $("ages-out").addEventListener("click", () => setZoom(zoom - 1));
  search.addEventListener("input", () => {
    filter();
    const first = search.value.trim() && ages.find((a) => !a.item.hidden);
    if (first) centre(first.x);
  });
  $("ages-show").addEventListener("click", () => {
    dialog.close();
    TimeCal.showAge(chosen);
    $("timeline").scrollIntoView({ block: "nearest" });
  });

  return { open };
})();
window.Ages = Ages;
