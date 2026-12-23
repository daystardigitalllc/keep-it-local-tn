(function () {
  "use strict";

  const form = document.getElementById("directory-form");
  const list = document.getElementById("directory-results");
  const status = document.getElementById("directory-results-status");
  const locationStatus = document.getElementById("directory-location-status");
  const useLocation = document.getElementById("use-location");
  const clearLocation = document.getElementById("clear-location");
  const more = document.getElementById("more-results");
  const filterNames = ["q", "category", "city", "county", "zip"];
  const pageSize = 24;
  const serviceTerms = {
    "plumbing": "plumber plumbers plumbing",
    "hvac": "hvac heating cooling air conditioner conditioning ac furnace heat pump ventilation",
    "electrical": "electrician electricians electrical",
    "roofing": "roofer roofers roof roofing",
    "landscaping and lawn care": "landscaper landscapers landscaping lawn mowing mower yard",
    "auto repair": "mechanic mechanics auto car repair",
    "cleaning services": "cleaner cleaners cleaning housekeeping maid",
    "tree service": "arborist arborists tree trimming removal",
    "pest control": "exterminator exterminators pest control"
  };
  let index;
  let nearby = null;
  let nearbyOff = false;
  let locationMessage = "";
  let locationRequest = 0;
  let checkedApproximateLocation = false;
  let limit = pageSize;

  function normalize(value) {
    return String(value || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "")
      .toLowerCase().replace(/['’]/g, "").replace(/[^a-z0-9]+/g, " ").trim();
  }

  function readFilters() {
    const params = new URLSearchParams(window.location.search);
    filterNames.forEach(name => { form.elements[name].value = params.get(name) || ""; });
    const place = (params.get("place") || "").trim();
    if (!form.elements.city.value && !form.elements.zip.value && place) {
      form.elements[/^\d{5}$/.test(place) ? "zip" : "city"].value = place;
    }
    nearbyOff = params.get("near") === "off";
  }

  function filters() {
    return Object.fromEntries(filterNames.map(name => [name, form.elements[name].value.trim()]));
  }

  function saveFilters(values) {
    const params = new URLSearchParams();
    filterNames.forEach(name => { if (values[name]) params.set(name, values[name]); });
    if (nearbyOff) params.set("near", "off");
    const query = params.toString();
    history.replaceState(history.state, "", window.location.pathname + (query ? "?" + query : ""));
  }

  function distance(a, b) {
    if (!a || !b) return Infinity;
    const rad = Math.PI / 180;
    const h = Math.sin((b[0] - a[0]) * rad / 2) ** 2 +
      Math.cos(a[0] * rad) * Math.cos(b[0] * rad) * Math.sin((b[1] - a[1]) * rad / 2) ** 2;
    return 3959 * 2 * Math.asin(Math.sqrt(Math.min(1, h)));
  }

  function create(tag, className, text) {
    const el = document.createElement(tag);
    if (className) el.className = className;
    if (text) el.textContent = text;
    return el;
  }

  function renderBusiness(match) {
    const { business, miles } = match;
    const row = create("li", "directory-business");
    const details = create("div", "directory-business-details");
    const title = create("h3");
    const link = create("a", "", business.name);
    link.href = "../business/" + encodeURIComponent(business.slug) + "/";
    title.append(link);
    details.append(title, create("p", "directory-meta", business.category + " · " + business.city + ", " + business.county + " County"));
    if (business.address) details.append(create("p", "directory-address", business.address));
    if (Number.isFinite(miles)) {
      details.append(create("p", "directory-distance", miles < 1 ? "Less than a mile to town" : "About " + Math.round(miles) + " mi to town"));
    }
    row.append(details);
    const actions = create("div", "directory-actions");
    const digits = business.phone.replace(/[^0-9+]/g, "");
    if (digits) {
      const call = create("a", "directory-call", "Call " + business.phone);
      call.href = "tel:" + digits;
      call.setAttribute("aria-label", "Call " + business.name + " at " + business.phone);
      actions.append(call);
    }
    const view = create("a", "directory-view", "View details");
    view.href = link.href;
    view.setAttribute("aria-label", "View details for " + business.name);
    actions.append(view);
    row.append(actions);
    return row;
  }

  function render() {
    const values = filters();
    const manual = Boolean(values.city || values.county || values.zip);
    const location = !manual && !nearbyOff && nearby;
    useLocation.hidden = manual || Boolean(location && location.precise);
    clearLocation.hidden = manual || (!location && !useLocation.disabled);
    locationStatus.textContent = manual ? "Using your city, county, or ZIP filters."
      : locationMessage || (location ? (location.precise ? "Sorted by distance from your location."
        : "Sorted by distance from " + (location.city || "your approximate location") + ".")
        : "Enter a city or ZIP, or use your location to see the closest matches.");
    if (!index) return;

    const query = normalize(values.q);
    const terms = query ? query.split(" ") : [];
    const city = normalize(values.city);
    const matches = index.filter(({ business, cityName, words }) =>
      (!values.category || business.category === values.category) &&
      (!city || cityName.includes(city)) &&
      (!values.county || business.county === values.county) &&
      (!values.zip || business.zip === values.zip) &&
      terms.every(term => words.has(term) || (term.length >= 3 && Array.from(words).some(word => word.startsWith(term))))
    ).map(({ business, name, category }) => ({
      business,
      miles: location ? distance(location.coords, business.coords) : Infinity,
      score: !query ? 0 : name === query ? 4 : name.startsWith(query) ? 3
        : name.includes(query) || category.includes(query) ? 2 : 1
    }));
    matches.sort((a, b) => Number.isFinite(a.miles) !== Number.isFinite(b.miles)
      ? (Number.isFinite(a.miles) ? -1 : 1)
      : (a.miles - b.miles || b.score - a.score || Number(b.business.claimed) - Number(a.business.claimed)
        || a.business.name.localeCompare(b.business.name)));

    const shown = matches.slice(0, limit);
    list.replaceChildren(...shown.map(renderBusiness));
    const total = matches.length;
    status.textContent = total
      ? (shown.length < total ? "Showing " + shown.length + " of " + total : String(total)) + (total === 1 ? " business" : " businesses")
      : "No businesses match. Try fewer filters, a nearby city, or a different service.";
    more.hidden = shown.length >= total;
  }

  function applyFilters() {
    limit = pageSize;
    const values = filters();
    saveFilters(values);
    useApproximateLocation(values);
    render();
  }

  function fetchJson(url) {
    return fetch(url).then(response => {
      if (!response.ok) throw new Error("Unable to load " + url);
      return response.json();
    });
  }

  readFilters();
  form.querySelector(".directory-location").hidden = false;
  form.addEventListener("submit", event => {
    event.preventDefault();
    applyFilters();
  });
  form.addEventListener("change", event => {
    if (event.target.name !== "q" && form.checkValidity()) applyFilters();
  });
  document.getElementById("clear-filters").addEventListener("click", event => {
    event.preventDefault();
    form.reset();
    applyFilters();
    form.elements.q.focus();
  });
  more.addEventListener("click", () => {
    const previousLimit = limit;
    limit += pageSize;
    render();
    list.children[previousLimit]?.querySelector("a")?.focus();
  });

  useLocation.addEventListener("click", () => {
    if (!navigator.geolocation) {
      locationMessage = "Location is unavailable in this browser. Search by city or ZIP.";
      render();
      return;
    }
    const request = ++locationRequest;
    useLocation.disabled = true;
    locationMessage = "Finding your location…";
    render();
    navigator.geolocation.getCurrentPosition(position => {
      if (request !== locationRequest) return;
      nearby = { coords: [position.coords.latitude, position.coords.longitude], precise: true };
      nearbyOff = false;
      useLocation.disabled = false;
      locationMessage = "";
      applyFilters();
    }, () => {
      if (request !== locationRequest) return;
      useLocation.disabled = false;
      locationMessage = nearby && !nearbyOff
        ? "Precise location is unavailable. Still using your approximate location."
        : "Couldn’t get your location. Search by city or ZIP.";
      render();
    }, { maximumAge: 300000, timeout: 8000 });
  });

  clearLocation.addEventListener("click", () => {
    locationRequest++;
    useLocation.disabled = false;
    if (nearby?.precise) nearby = null;
    nearbyOff = true;
    locationMessage = "";
    applyFilters();
    useLocation.focus();
  });

  status.textContent = "Loading businesses…";
  fetchJson("../search-index.json").then(data => {
    index = data.map(business => {
      const name = normalize(business.name);
      const category = normalize(business.category);
      const cityName = normalize(business.city);
      const text = [name, category, cityName, normalize(business.county),
        normalize(business.description), serviceTerms[category] || ""].join(" ");
      return { business, name, category, cityName, words: new Set(text.trim().split(/ +/)) };
    });
    render();
  }).catch(() => {
    status.textContent = "Businesses couldn’t load. Refresh this page to try again.";
  });

  function useApproximateLocation(values) {
    if (checkedApproximateLocation || nearbyOff || nearby?.precise || values.city || values.county || values.zip) return;
    checkedApproximateLocation = true;
    fetchJson("../api/near").then(loc => {
      if (!nearbyOff && !nearby?.precise && loc.region === "TN" &&
          Number.isFinite(loc.lat) && Number.isFinite(loc.lng)) {
        nearby = { coords: [loc.lat, loc.lng], city: loc.city };
        render();
      }
    }).catch(() => { /* Manual location and statewide search remain available. */ });
  }
  useApproximateLocation(filters());
  render();
})();
