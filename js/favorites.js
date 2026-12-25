// Favourites: a heart beside every text in the reader. Pressing it adds the
// text to the signed-in account; a heart flies to the account button to show
// where it went. The list is on the account page.
const Favorites = (() => {
  const { t, el } = M;
  const KEY = "mouseion.favorites";
  const PENDING = "mouseion.favorites.pending";
  const HEART = "M12 20.5C5.6 16 3 12.6 3 9a4.6 4.6 0 0 1 9-1.6A4.6 4.6 0 0 1 21 9c0 3.6-2.6 7-9 11.5z";

  const list = () => M.accountList(KEY);
  const key = (f) => f.work + "/" + f.slug;
  const has = (work, slug) => list().some((f) => f.work === work && f.slug === slug);

  function heart(cls) {
    const NS = "http://www.w3.org/2000/svg";
    const s = document.createElementNS(NS, "svg");
    s.setAttribute("viewBox", "0 0 24 24");
    s.setAttribute("class", "heart" + (cls ? " " + cls : ""));
    s.setAttribute("aria-hidden", "true");
    const p = document.createElementNS(NS, "path");
    p.setAttribute("d", HEART);
    s.appendChild(p);
    return s;
  }

  // fav: { work, slug, titles, name, lang }
  function add(fav) {
    return M.saveAccountList(KEY, [...list().filter((f) => key(f) !== key(fav)), { ...fav, added: new Date().toISOString() }]);
  }

  function remove(fav) {
    return M.saveAccountList(KEY, list().filter((f) => key(f) !== key(fav)));
  }

  // The heart button for a text. Without a readable text it can't be pressed.
  function button(fav) {
    const b = el("button", "pane-btn fav-btn");
    b.type = "button";
    b.appendChild(heart());
    const sync = () => {
      const on = !!fav && has(fav.work, fav.slug);
      b.setAttribute("aria-pressed", String(on));
      b.title = t(on ? "favRemove" : "favAdd");
      b.setAttribute("aria-label", b.title);
    };
    b.disabled = !fav;
    sync();
    b.addEventListener("click", () => {
      if (!M.user()) {
        // Remembered, and added as soon as the visitor signs in.
        try { sessionStorage.setItem(PENDING, JSON.stringify(fav)); } catch (e) { /* not kept */ }
        M.toast(t("favSignIn"), t("signIn"), "#/account");
        return;
      }
      const on = has(fav.work, fav.slug);
      if (!(on ? remove(fav) : add(fav))) { M.toast(t("saveFailed")); return; }
      // The same text may be open in two panes.
      document.querySelectorAll(".fav-btn").forEach((x) => x.dispatchEvent(new Event("favsync")));
      if (!on) { fly(b); M.toast(t("favAdded"), t("favorites"), "#/account"); }
    });
    b.addEventListener("favsync", sync);
    return b;
  }

  // ---------- the heart that flies to the account ----------

  function fly(from) {
    let target = document.getElementById("account-btn");
    const r = target.getBoundingClientRect();
    let ghost = null;
    if (r.bottom < 4) {
      // The top bar is scrolled out of view: show the account button in the
      // corner for a moment, so the heart has somewhere visible to go.
      ghost = target.cloneNode(true);
      ghost.removeAttribute("id");
      ghost.className += " account-ghost";
      ghost.setAttribute("aria-hidden", "true");
      ghost.tabIndex = -1;
      ghost.style.left = r.left + "px";
      document.body.appendChild(ghost);
      target = ghost;
    }
    const land = () => {
      target.classList.add("got-heart");
      setTimeout(() => {
        target.classList.remove("got-heart");
        if (ghost) ghost.remove();
      }, 1400);
    };
    const a = from.getBoundingClientRect(), z = target.getBoundingClientRect();
    if (matchMedia("(prefers-reduced-motion: reduce)").matches || !from.animate) return land();
    const h = heart("flying");
    document.body.appendChild(h);
    const x0 = a.left + a.width / 2, y0 = a.top + a.height / 2;
    const x1 = z.left + z.width / 2, y1 = z.top + z.height / 2;
    const place = (x, y, k) => `translate(${x}px, ${y}px) translate(-50%, -50%) scale(${k})`;
    // Up a little first, then in an arc to the button.
    const steps = [];
    for (let i = 0; i <= 20; i++) {
      const p = i / 20, q = 1 - p;
      const cx = x0 + (x1 - x0) * 0.25, cy = Math.min(y0, y1) - 40;
      steps.push({
        transform: place(q * q * x0 + 2 * q * p * cx + p * p * x1, q * q * y0 + 2 * q * p * cy + p * p * y1, 1 + 0.9 * Math.sin(Math.PI * p) - 0.25 * p),
        opacity: p > 0.92 ? 0.4 : 1,
      });
    }
    const go = h.animate(steps, { duration: 900, easing: "cubic-bezier(.45,.05,.35,1)" });
    go.onfinish = go.oncancel = () => { h.remove(); land(); };
  }

  // ---------- the list on the account page ----------

  function renderList(box) {
    box.textContent = "";
    const favs = list().slice().reverse();
    box.appendChild(el("h3", "settings-title", t("favorites")));
    if (!favs.length) {
      box.appendChild(el("p", "settings-note", t("favNone")));
      return;
    }
    const ul = el("ul", "fav-list");
    for (const f of favs) {
      const li = el("li");
      const a = el("a");
      a.href = "#/" + f.work + "/" + f.slug;
      a.appendChild(el("span", "fav-title", M.pick(f.titles) || f.work));
      a.appendChild(el("span", "fav-name", f.name + (f.lang ? " · " + M.langName(f.lang) : "")));
      const x = el("button", "pane-btn fav-btn");
      x.type = "button";
      x.appendChild(heart());
      x.setAttribute("aria-pressed", "true");
      x.title = t("favRemove");
      x.setAttribute("aria-label", t("favRemove") + ": " + (M.pick(f.titles) || f.work) + ", " + f.name);
      x.addEventListener("click", () => { remove(f); renderList(box); });
      li.append(a, x);
      ul.appendChild(li);
    }
    box.appendChild(ul);
  }

  // Called after signing in: the heart pressed before is now added.
  function addPending() {
    try {
      const fav = JSON.parse(sessionStorage.getItem(PENDING) || "null");
      sessionStorage.removeItem(PENDING);
      if (fav && add(fav)) M.toast(t("favAdded"), t("favorites"), "#/account");
    } catch (e) { /* nothing pending */ }
  }

  return { button, renderList, addPending, list };
})();
window.Favorites = Favorites;
