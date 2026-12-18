/* Keep It Local TN - plain JS, no dependencies.
   Jobs: home page search, the claim form, and the add-your-business form.
   Both forms POST JSON to /api/contact (functions/api/contact.js), which
   emails the submission through DayStar's Amazon SES mail service. The
   "request" field carries "KILT claim: ..." or "KILT new business: ...",
   which is what the submission processor searches the inbox for. */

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
        /* Owner-verified listings first; sort is stable otherwise. */
        data.sort(function (a, b) { return (b.claimed ? 1 : 0) - (a.claimed ? 1 : 0); });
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

  /* ---------- Listings near the visitor (home page) ----------
     Cloudflare gives an approximate location from the visitor's connection
     (functions/api/near.js), so there is no permission prompt. Outside
     Tennessee, or if anything fails, the built-in Lebanon row stays.
     Preview any town with ?city=Gallatin */
  var nearList = document.getElementById("near-list");
  var nearTitle = document.getElementById("near-title");
  if (nearList && nearTitle) {
    var asked = new URLSearchParams(window.location.search).get("city");
    var where = asked ? Promise.resolve(null) : fetch("api/near").then(function (r) {
      return r.ok ? r.json() : Promise.reject();
    });
    where.then(function (loc) {
      if (!asked && (!loc || loc.region !== "TN" || !isFinite(loc.lat) || !isFinite(loc.lng))) return;
      return fetch("nearby.json").then(function (r) { return r.json(); }).then(function (data) {
        var names = Object.keys(data.cities);
        var wanted = String(asked || loc.city || "").toLowerCase();
        var city = names.filter(function (n) { return n.toLowerCase() === wanted; })[0];
        var at = asked ? (city && data.cities[city]) : [loc.lat, loc.lng];
        if (!at) return;
        function miles(n) {
          var c = data.cities[n];
          if (!c) return 1e6;
          var y = (c[0] - at[0]) * 69, x = (c[1] - at[1]) * 56;
          return Math.sqrt(x * x + y * y);
        }
        var nearest = names.slice().sort(function (a, b) { return miles(a) - miles(b); })[0];
        var home = city || nearest;
        var county = data.businesses.filter(function (b) { return b.city === home; })[0].county;
        function tier(b) { return b.city === city ? 0 : b.county === county ? 1 : 2; }
        var picks = data.businesses.slice().sort(function (a, b) {
          return (tier(a) - tier(b)) ||
            (tier(a) === 2 ? miles(a.city) - miles(b.city) : 0) ||
            (b.claimed - a.claimed) || (b.service - a.service) ||
            (miles(a.city) - miles(b.city));
        }).slice(0, 12);
        picks.sort(function (a, b) { return b.claimed - a.claimed; });
        var inCity = data.businesses.filter(function (b) { return b.city === city; }).length;
        var inCounty = data.businesses.filter(function (b) { return b.county === county; }).length;
        var place = asked ? city : (loc.city || nearest);
        nearTitle.textContent = inCity >= 4 ? "Recommended in " + city
          : inCounty >= 4 && miles(home) < 15 ? "Recommended in " + county + " County"
          : "Recommended near " + place;
        nearList.innerHTML = picks.map(function (b) { return b.html; }).join("");
      });
    }).catch(function () { /* keep the default row */ });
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
      alert((message || "Something went wrong sending that.") + " Please try again in a few minutes.");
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

  /* Optional logo upload: shrink the image in the browser and send it as
     base64 fields with the form. PNG/WebP keep transparency; SVG passes
     through as text. Calls back with {name, type, data}, null when no file
     was picked, or false when the file cannot be used. */
  function readLogo(input, cb) {
    var file = input && input.files && input.files[0];
    if (!file) { cb(null); return; }
    if (file.size > 3 * 1024 * 1024) {
      alert("That logo file is over 3 MB. Please pick a smaller one.");
      cb(false); return;
    }
    if (file.type === "image/svg+xml") {
      var reader = new FileReader();
      reader.onload = function () {
        var b64 = btoa(unescape(encodeURIComponent(String(reader.result))));
        if (b64.length > 120000) {
          alert("That SVG logo is too large. Please send a PNG or JPG instead.");
          cb(false); return;
        }
        cb({ name: file.name, type: "image/svg+xml", data: b64 });
      };
      reader.onerror = function () { cb(false); };
      reader.readAsText(file);
      return;
    }
    var url = URL.createObjectURL(file);
    var img = new Image();
    img.onload = function () {
      var maxDim = 700;
      function render(dim) {
        var scale = Math.min(1, dim / Math.max(img.naturalWidth, img.naturalHeight));
        var w = Math.max(1, Math.round(img.naturalWidth * scale));
        var h = Math.max(1, Math.round(img.naturalHeight * scale));
        var c = document.createElement("canvas");
        c.width = w; c.height = h;
        c.getContext("2d").drawImage(img, 0, 0, w, h);
        return (file.type === "image/png" || file.type === "image/webp")
          ? c.toDataURL("image/png") : c.toDataURL("image/jpeg", 0.92);
      }
      var out = render(maxDim);
      var tries = 0;
      while (out.length > 400000 && tries < 3) {
        maxDim = Math.round(maxDim * 0.7);
        out = render(maxDim);
        tries++;
      }
      URL.revokeObjectURL(url);
      if (out.length > 400000) {
        alert("That logo is still too large after shrinking. Please try a smaller file.");
        cb(false); return;
      }
      cb({ name: file.name, type: out.indexOf("image/png") > -1 ? "image/png" : "image/jpeg", data: out.split(",")[1] || "" });
    };
    img.onerror = function () {
      URL.revokeObjectURL(url);
      alert("That file does not look like an image we can use. Please try a PNG or JPG.");
      cb(false);
    };
    img.src = url;
  }
  function attachLogo(payload, input, send) {
    readLogo(input, function (logo) {
      if (logo === false) return;
      if (logo) {
        payload.logo_name = logo.name;
        payload.logo_type = logo.type;
        payload.logo_data = logo.data;
      }
      send();
    });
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
      var payload = {
        form: "Claim a listing",
        request: "KILT claim: " + val("claim-business"),
        business_name: val("claim-business"),
        name: val("claim-owner"),
        email: email,
        phone: val("claim-phone"),
        message: val("claim-corrections")
      };
      attachLogo(payload, document.getElementById("claim-logo"), function () {
        sendForm(payload, "thanks/", claimForm);
      });
    });
  }

  var addForm = document.getElementById("add-form");
  if (addForm) {
    addForm.addEventListener("submit", function (e) {
      e.preventDefault();
      var email = val("add-email");
      var payload = {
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
      };
      attachLogo(payload, document.getElementById("add-logo"), function () {
        sendForm(payload, "thanks/", addForm);
      });
    });
  }
})();
