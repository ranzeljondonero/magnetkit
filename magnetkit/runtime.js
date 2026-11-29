/* MagnetKit runtime: tabs, personalised links, checklist, table filters, calculators, copy buttons. No dependencies. */
(function () {
  var params = new URLSearchParams(location.search);
  var store = {
    get: function (k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set: function (k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private mode: progress just isn't saved */ } }
  };

  // Personalised links: ?firm=Acme&area=Leeds fills every {{firm|fallback}} token. textContent only, never HTML.
  document.querySelectorAll("[data-p]").forEach(function (el) {
    var v = (params.get(el.dataset.p) || "").trim().slice(0, 80);
    if (v) el.textContent = v;
  });

  // Tabs (keyboard: left/right arrows), remembered in the URL hash so links can open a tab.
  var btns = Array.prototype.slice.call(document.querySelectorAll(".tab-btn"));
  function openTab(id, focus) {
    btns.forEach(function (b) {
      var on = b.dataset.tab === id;
      b.setAttribute("aria-selected", on ? "true" : "false");
      b.tabIndex = on ? 0 : -1;
      document.getElementById("panel-" + b.dataset.tab).hidden = !on;
      if (on && focus) b.focus();
    });
  }
  btns.forEach(function (b, i) {
    b.addEventListener("click", function () {
      openTab(b.dataset.tab);
      history.replaceState(null, "", location.pathname + location.search + "#" + b.dataset.tab);
    });
    b.addEventListener("keydown", function (e) {
      var j = e.key === "ArrowRight" ? i + 1 : e.key === "ArrowLeft" ? i - 1 : null;
      if (j === null) return;
      e.preventDefault();
      var n = btns[(j + btns.length) % btns.length];
      openTab(n.dataset.tab, true);
    });
  });
  var start = location.hash.slice(1);
  if (btns.length) openTab(btns.some(function (b) { return b.dataset.tab === start; }) ? start : btns[0].dataset.tab);

  // Checklists: progress bar, saved per page in this browser only.
  document.querySelectorAll("[data-checklist]").forEach(function (box) {
    var key = "mk:" + location.pathname + ":" + box.dataset.checklist;
    var inputs = box.querySelectorAll("input[type=checkbox]");
    var saved = (store.get(key) || "").split(",");
    function update() {
      var done = 0, ids = [];
      inputs.forEach(function (c) { if (c.checked) { done++; ids.push(c.id); } });
      box.querySelector(".progress-fill").style.width = (inputs.length ? done / inputs.length * 100 : 0) + "%";
      box.querySelector(".progress-count").textContent = done + " of " + inputs.length;
      store.set(key, ids.join(","));
    }
    inputs.forEach(function (c) { c.checked = saved.indexOf(c.id) > -1; c.addEventListener("change", update); });
    update();
  });

  // Tables: one filter group per filterable column, plus free-text search.
  document.querySelectorAll("[data-table]").forEach(function (box) {
    var rows = box.querySelectorAll("tbody tr");
    var search = box.querySelector(".search");
    var count = box.querySelector(".table-count");
    var active = {};
    function apply() {
      var q = search ? search.value.trim().toLowerCase() : "";
      var shown = 0;
      rows.forEach(function (r) {
        var ok = Object.keys(active).every(function (col) { return active[col] === "*" || r.dataset[col] === active[col]; });
        if (ok && q) ok = r.textContent.toLowerCase().indexOf(q) > -1;
        r.hidden = !ok;
        if (ok) shown++;
      });
      if (count) count.textContent = "Showing " + shown + " of " + rows.length;
    }
    box.querySelectorAll(".filter-btn").forEach(function (b) {
      active[b.dataset.col] = active[b.dataset.col] || "*";
      b.addEventListener("click", function () {
        box.querySelectorAll('.filter-btn[data-col="' + b.dataset.col + '"]').forEach(function (o) {
          o.setAttribute("aria-pressed", o === b ? "true" : "false");
        });
        active[b.dataset.col] = b.dataset.val;
        apply();
      });
    });
    if (search) search.addEventListener("input", apply);
    apply();
  });

  // Calculators: outputs are formulas over the input ids, written by the magnet's author in its YAML.
  document.querySelectorAll("[data-calc]").forEach(function (box) {
    var inputs = box.querySelectorAll("input[data-var]");
    var outs = box.querySelectorAll("[data-formula]");
    var fns = [];
    var names = Array.prototype.map.call(inputs, function (i) { return i.dataset.var; });
    outs.forEach(function (o) {
      try { fns.push(new Function(names.join(","), "return (" + o.dataset.formula + ");")); }
      catch (e) { fns.push(function () { return NaN; }); }
    });
    function run() {
      var vals = Array.prototype.map.call(inputs, function (i) { return parseFloat(i.value) || 0; });
      outs.forEach(function (o, k) {
        var v = fns[k].apply(null, vals);
        var d = parseInt(o.dataset.decimals || "0", 10);
        o.textContent = isFinite(v)
          ? (o.dataset.prefix || "") + v.toLocaleString(undefined, { maximumFractionDigits: d, minimumFractionDigits: d }) + (o.dataset.suffix || "")
          : "–";
      });
    }
    inputs.forEach(function (i) { i.addEventListener("input", run); });
    run();
  });

  // Copy buttons on templates (copies what the reader sees, personalisation included).
  document.querySelectorAll(".copy-btn").forEach(function (b) {
    b.addEventListener("click", function () {
      var text = b.parentElement.querySelector("pre").innerText;
      var done = function () { b.textContent = "Copied"; setTimeout(function () { b.textContent = "Copy"; }, 1500); };
      if (navigator.clipboard) navigator.clipboard.writeText(text).then(done, function () { b.textContent = "Select and copy"; });
      else b.textContent = "Select and copy";
    });
  });
})();
