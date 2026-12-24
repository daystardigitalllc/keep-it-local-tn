/* Keep It Local TN - plain JS, no dependencies.
   Jobs: navigation, nearby homepage listings, and business forms.
   Both forms POST JSON to /api/contact (functions/api/contact.js), which
   emails the submission through DayStar's Amazon SES mail service. The
   "request" field carries "KILT claim: ..." or "KILT new business: ...",
   which is what the submission processor searches the inbox for. */

(function () {
  "use strict";

  var nav = document.querySelector(".main-nav");
  if (nav) {
    var toggle = nav.querySelector(".nav-toggle");
    var menus = Array.from(nav.querySelectorAll(".nav-menu"));
    function closeMenus() {
      menus.forEach(function (menu) { menu.open = false; });
    }
    nav.classList.add("nav-enhanced");
    toggle.hidden = false;
    toggle.addEventListener("click", function () {
      var open = toggle.getAttribute("aria-expanded") === "true";
      toggle.setAttribute("aria-expanded", String(!open));
      if (open) closeMenus();
    });
    menus.forEach(function (menu) {
      menu.addEventListener("toggle", function () {
        if (menu.open) menus.filter(function (other) { return other !== menu; })
          .forEach(function (other) { other.open = false; });
      });
    });
    document.addEventListener("click", function (event) {
      if (!nav.contains(event.target)) {
        closeMenus();
        toggle.setAttribute("aria-expanded", "false");
      }
    });
    nav.addEventListener("keydown", function (event) {
      if (event.key !== "Escape") return;
      var openMenu = menus.find(function (menu) { return menu.open; });
      if (openMenu) {
        openMenu.open = false;
        openMenu.querySelector("summary").focus();
      } else if (toggle.getAttribute("aria-expanded") === "true") {
        toggle.setAttribute("aria-expanded", "false");
        toggle.focus();
      }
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
      if (!asked && (!loc || loc.region !== "TN" || !Number.isFinite(loc.lat) || !Number.isFinite(loc.lng))) return;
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

  var spotForm = document.getElementById("spotlight-form");
  if (spotForm) {
    var spotBiz = new URLSearchParams(window.location.search).get("business");
    if (spotBiz) document.getElementById("spot-business").value = spotBiz;
    spotForm.addEventListener("submit", function (e) {
      e.preventDefault();
      sendForm({
        form: "Get spotlighted",
        request: "KILT spotlight request: " + val("spot-business"),
        business_name: val("spot-business"),
        name: val("spot-owner"),
        email: val("spot-email"),
        phone: val("spot-phone"),
        city: val("spot-city"),
        facebook: val("spot-facebook"),
        message: val("spot-about")
      }, "thanks/", spotForm);
    });
  }
})();
