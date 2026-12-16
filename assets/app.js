/* Keep It Local TN - plain JS, no dependencies.
   Jobs: home page search, the claim form, and the add-your-business form.
   Both forms POST JSON to /api/contact (functions/api/contact.js), which
   emails the submission through DayStar's Amazon SES mail service. The
   "request" field carries "KILT claim: ..." or "KILT new business: ...",
   which is what the submission processor searches the inbox for. */
var CLAIMS_EMAIL = "claims@keepitlocaltn.com"; /* claims inbox on the site domain */

(function () {
  "use strict";

  /* ---------- Search (home page) ---------- */
  var input = document.getElementById("site-search");
  var townInput = document.getElementById("site-town");
  var results = document.getElementById("search-results");
  var acList = document.getElementById("ac-list");
  if (input && results) {
    var index = null;
    var categories = [];
    var prefix = input.getAttribute("data-prefix") || "";
    var acItems = [];
    var acActive = -1;

    function render(list, query) {
      if (!query) { results.innerHTML = ""; return; }
      if (!list.length) {
        results.innerHTML = '<p class="none">No matches for "' + query + '". Try a business name, a trade, or a town.</p>';
        return;
      }
      results.innerHTML = list.slice(0, 8).map(function (b) {
        return '<a href="' + prefix + "business/" + b.slug + '/">' +
          "<strong>" + b.name + "</strong>" +
          "<small>" + b.category + " - " + b.city + "</small></a>";
      }).join("");
    }
    function townMatches(b, town) {
      if (!town) return true;
      if (/^\d{5}$/.test(town)) return b.zip === town;
      return b.city.toLowerCase().indexOf(town) !== -1;
    }
    function run() {
      var q = input.value.trim().toLowerCase();
      var town = townInput ? townInput.value.trim().toLowerCase() : "";
      if (!q && !town) { render([], ""); return; }
      if (!index) return;
      var hits = index.filter(function (b) {
        var matchesQuery = !q || (b.name + " " + b.category + " " + b.city + " " + b.description)
          .toLowerCase().indexOf(q) !== -1;
        return matchesQuery && townMatches(b, town);
      });
      render(hits, input.value.trim() || (townInput ? townInput.value.trim() : ""));
    }

    /* ----- Autocomplete on the service field: categories first, then names ----- */
    function hideAc() {
      if (acList) { acList.hidden = true; acList.innerHTML = ""; }
      acItems = []; acActive = -1;
      input.setAttribute("aria-expanded", "false");
    }
    function showAc() {
      if (!acList || !index) return;
      var q = input.value.trim().toLowerCase();
      if (!q) { hideAc(); return; }
      var cats = categories.filter(function (c) {
        return c.toLowerCase().indexOf(q) !== -1;
      }).map(function (c) { return { label: c, hint: "Category", value: c }; });
      var names = index.filter(function (b) {
        return b.name.toLowerCase().indexOf(q) !== -1;
      }).slice(0, 5).map(function (b) {
        return { label: b.name, hint: b.category + " - " + b.city, value: b.name };
      });
      acItems = cats.concat(names).slice(0, 8);
      if (!acItems.length) { hideAc(); return; }
      acList.innerHTML = acItems.map(function (it, i) {
        return '<button type="button" class="ac-item" role="option" data-i="' + i + '">' +
          "<span>" + it.label + "</span><small>" + it.hint + "</small></button>";
      }).join("");
      acList.hidden = false;
      input.setAttribute("aria-expanded", "true");
      Array.prototype.forEach.call(acList.querySelectorAll(".ac-item"), function (el) {
        el.addEventListener("mousedown", function (e) {
          e.preventDefault();
          pickAc(parseInt(el.getAttribute("data-i"), 10));
        });
      });
    }
    function pickAc(i) {
      if (i < 0 || i >= acItems.length) return;
      input.value = acItems[i].value;
      hideAc();
      run();
    }
    function markActive() {
      Array.prototype.forEach.call(acList.querySelectorAll(".ac-item"), function (el, i) {
        if (i === acActive) el.classList.add("active"); else el.classList.remove("active");
      });
    }
    input.addEventListener("input", function () { run(); showAc(); });
    input.addEventListener("focus", showAc);
    input.addEventListener("blur", function () { setTimeout(hideAc, 120); });
    input.addEventListener("keydown", function (e) {
      if (!acItems.length) return;
      if (e.key === "ArrowDown") { e.preventDefault(); acActive = Math.min(acActive + 1, acItems.length - 1); markActive(); }
      else if (e.key === "ArrowUp") { e.preventDefault(); acActive = Math.max(acActive - 1, 0); markActive(); }
      else if (e.key === "Enter" && acActive >= 0) { e.preventDefault(); pickAc(acActive); }
      else if (e.key === "Escape") { hideAc(); }
    });

    fetch(prefix + "search-index.json")
      .then(function (r) { return r.json(); })
      .then(function (data) {
        index = data;
        var seen = {};
        data.forEach(function (b) { seen[b.category] = true; });
        categories = Object.keys(seen).sort();
        run();
      })
      .catch(function () { /* search stays quiet if the index fails to load */ });
    if (townInput) townInput.addEventListener("input", run);
    var form = document.getElementById("search-form");
    if (form) form.addEventListener("submit", function (e) { e.preventDefault(); hideAc(); run(); });

    /* ----- Popular category chips ----- */
    Array.prototype.forEach.call(document.querySelectorAll(".pop-chip"), function (chip) {
      chip.addEventListener("click", function () {
        input.value = chip.getAttribute("data-q") || chip.textContent.trim();
        hideAc();
        run();
        results.scrollIntoView({ behavior: "smooth", block: "nearest" });
      });
    });
  }

  /* ---------- Forms (claim + add your business) ---------- */
  function val(id) {
    var el = document.getElementById(id);
    return el ? el.value.trim() : "";
  }
  function sendForm(payload, thanksPath, form) {
    var btn = form.querySelector('button[type="submit"]');
    var label = btn ? btn.textContent : "";
    var trap = form.querySelector('input[name="website"]');
    payload.website = trap ? trap.value : "";
    if (btn) { btn.disabled = true; btn.textContent = "Sending..."; }
    function fail(message) {
      if (btn) { btn.disabled = false; btn.textContent = label; }
      alert((message || "Something went wrong sending that.") + " You can also email " + CLAIMS_EMAIL + " and we will take care of it.");
    }
    fetch("/api/contact", {
      method: "POST",
      headers: { "Content-Type": "application/json", "Accept": "application/json" },
      body: JSON.stringify(payload)
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if (r.ok && j.ok) { window.location.href = thanksPath; }
        else { fail(r.status === 400 ? j.error : ""); }
      });
    }).catch(function () { fail(); });
  }

  var claimForm = document.getElementById("claim-form");
  if (claimForm) {
    /* Prefill the business name when arriving from a listing page. */
    var params = new URLSearchParams(window.location.search);
    var biz = params.get("business");
    if (biz) {
      var nameField = document.getElementById("claim-business");
      if (nameField) nameField.value = biz;
    }
    claimForm.addEventListener("submit", function (e) {
      e.preventDefault();
      var email = val("claim-email");
      sendForm({
        form: "Claim a listing",
        request: "KILT claim: " + val("claim-business"),
        business_name: val("claim-business"),
        name: val("claim-owner"),
        email: email,
        phone: val("claim-phone"),
        message: val("claim-corrections")
      }, "thanks/", claimForm);
    });
  }

  var addForm = document.getElementById("add-form");
  if (addForm) {
    addForm.addEventListener("submit", function (e) {
      e.preventDefault();
      var email = val("add-email");
      sendForm({
        form: "Add a business",
        request: "KILT new business: " + val("add-business"),
        business_name: val("add-business"),
        name: val("add-owner"),
        email: email,
        phone: val("add-phone"),
        address: val("add-address"),
        city: val("add-city"),
        county: val("add-county"),
        category: val("add-category"),
        business_website: val("add-website"),
        hours: val("add-hours"),
        message: val("add-description")
      }, "thanks/", addForm);
    });
  }
})();
