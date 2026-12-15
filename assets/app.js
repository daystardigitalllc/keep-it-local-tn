/* Keep It Local TN - plain JS, no dependencies.
   Two jobs: home page search, and the claim form.
   CLAIM FORM BACKEND: there is no backend yet. When a form endpoint
   exists, set FORM_ENDPOINT below to its URL and the form will POST
   JSON to it instead of opening the visitor's email app. */
var FORM_ENDPOINT = "";
var CLAIMS_EMAIL = "claims@keepitlocaltn.com"; /* claims inbox on the site domain (purchase pending) */

(function () {
  "use strict";

  /* ---------- Search (home page) ---------- */
  var input = document.getElementById("site-search");
  var townInput = document.getElementById("site-town");
  var results = document.getElementById("search-results");
  if (input && results) {
    var index = null;
    var prefix = input.getAttribute("data-prefix") || "";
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
    function run() {
      var q = input.value.trim().toLowerCase();
      var town = townInput ? townInput.value.trim().toLowerCase() : "";
      if (!q && !town) { render([], ""); return; }
      if (!index) return;
      var hits = index.filter(function (b) {
        var matchesQuery = !q || (b.name + " " + b.category + " " + b.city + " " + b.description)
          .toLowerCase().indexOf(q) !== -1;
        var matchesTown = !town || b.city.toLowerCase().indexOf(town) !== -1;
        return matchesQuery && matchesTown;
      });
      render(hits, input.value.trim() || (townInput ? townInput.value.trim() : ""));
    }
    fetch(prefix + "search-index.json")
      .then(function (r) { return r.json(); })
      .then(function (data) { index = data; run(); })
      .catch(function () { /* search stays quiet if the index fails to load */ });
    input.addEventListener("input", run);
    if (townInput) townInput.addEventListener("input", run);
    var form = document.getElementById("search-form");
    if (form) form.addEventListener("submit", function (e) { e.preventDefault(); run(); });
  }

  /* ---------- Claim form ---------- */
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
      var data = {
        business_name: document.getElementById("claim-business").value.trim(),
        owner_name: document.getElementById("claim-owner").value.trim(),
        email: document.getElementById("claim-email").value.trim(),
        phone: document.getElementById("claim-phone").value.trim(),
        corrections: document.getElementById("claim-corrections").value.trim()
      };
      if (FORM_ENDPOINT) {
        fetch(FORM_ENDPOINT, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data)
        }).then(function () {
          window.location.href = "thanks/";
        }).catch(function () {
          alert("Something went wrong sending the claim. Please email " + CLAIMS_EMAIL + " instead.");
        });
        return;
      }
      /* No backend yet: open the visitor's email app with the claim prefilled. */
      var subject = "Listing claim: " + data.business_name;
      var body = [
        "Business name: " + data.business_name,
        "Owner name: " + data.owner_name,
        "Email: " + data.email,
        "Phone: " + data.phone,
        "",
        "Corrections or website address:",
        data.corrections
      ].join("\n");
      window.location.href = "mailto:" + CLAIMS_EMAIL +
        "?subject=" + encodeURIComponent(subject) +
        "&body=" + encodeURIComponent(body);
      var note = document.getElementById("claim-sent-note");
      if (note) note.hidden = false;
    });
  }
})();
