/*
 * 3D price map (MapLibre GL). Every district becomes a column: a circle
 * around its centre, pushed up by its average price per m². The columns grow
 * out of the ground when the page opens, and the camera tilts into 3D.
 */
(function () {
  const box = document.getElementById("price-map");
  // Without internet MapLibre does not load, and the fallback message stays
  if (!box || typeof maplibregl === "undefined") return;

  const districts = JSON.parse(box.dataset.districts);
  const listings = JSON.parse(box.dataset.listings);
  if (!districts.length) return;
  box.innerHTML = "";

  const euro = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
  const money = (value) => "€ " + euro.format(value);
  const prices = districts.map((d) => d.price_sqm);
  const lowest = Math.min(...prices);
  const highest = Math.max(...prices);

  // Height in metres: the cheapest district still gets a short column,
  // the dearest one is about 2.5 km tall, so the differences are easy to see
  const height = (p) => 300 + ((p - lowest) / (highest - lowest)) * 2200;

  // A circle as a polygon with 40 corners; radius in metres
  function circle(lng, lat, radius) {
    const points = [];
    const dLat = radius / 111320;
    const dLng = radius / (111320 * Math.cos((lat * Math.PI) / 180));
    for (let i = 0; i <= 40; i++) {
      const a = (i / 40) * 2 * Math.PI;
      points.push([lng + dLng * Math.cos(a), lat + dLat * Math.sin(a)]);
    }
    return [points];
  }

  const columns = {
    type: "FeatureCollection",
    features: districts.map((d, i) => ({
      type: "Feature",
      id: i,
      properties: { name: d.name, price: d.price_sqm, height: height(d.price_sqm) },
      geometry: { type: "Polygon", coordinates: circle(d.lng, d.lat, 650) },
    })),
  };

  const listingPoints = {
    type: "FeatureCollection",
    features: listings.map((p) => ({
      type: "Feature",
      properties: { title: p.title, price: p.price, position: p.position || "none", url: p.url },
      geometry: { type: "Point", coordinates: [p.lng, p.lat] },
    })),
  };

  const map = new maplibregl.Map({
    container: box,
    center: [11.565, 48.135],
    zoom: 11.2,
    pitch: 0,
    bearing: 0,
    maxPitch: 70,
    attributionControl: { compact: true },
    style: {
      version: 8,
      sources: {
        osm: {
          type: "raster",
          tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
          tileSize: 256,
          maxzoom: 19,
          attribution: "© OpenStreetMap contributors",
        },
      },
      // A pale base map, so the coloured columns stand out
      layers: [{ id: "osm", type: "raster", source: "osm",
                 paint: { "raster-saturation": -0.85, "raster-brightness-min": 0.15,
                          "raster-contrast": -0.1 } }],
    },
  });
  map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "top-right");

  // Grows the columns from 0 to full height
  function grow(duration) {
    const started = performance.now();
    function frame(now) {
      const t = Math.min((now - started) / duration, 1);
      const eased = 1 - Math.pow(1 - t, 3);
      map.setPaintProperty("columns", "fill-extrusion-height", ["*", ["get", "height"], eased]);
      if (t < 1) requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }

  map.on("load", function () {
    map.addSource("columns", { type: "geojson", data: columns });
    map.addLayer({
      id: "columns",
      type: "fill-extrusion",
      source: "columns",
      paint: {
        "fill-extrusion-color": [
          "case", ["boolean", ["feature-state", "selected"], false], "#1f5f8b",
          ["interpolate", ["linear"], ["get", "price"],
            lowest, "#2a9d8f",
            (lowest + highest) / 2, "#e9c46a",
            highest, "#d1495b"],
        ],
        "fill-extrusion-height": 0,
        "fill-extrusion-opacity": 0.88,
        "fill-extrusion-vertical-gradient": true,
      },
    });

    map.addSource("listings", { type: "geojson", data: listingPoints });
    map.addLayer({
      id: "listings",
      type: "circle",
      source: "listings",
      layout: { visibility: "none" },
      paint: {
        "circle-radius": 6,
        "circle-stroke-width": 2,
        "circle-stroke-color": "#ffffff",
        "circle-color": ["match", ["get", "position"],
          "high", "#b3261e", "low", "#0f8a5f", "fair", "#5f6b7a", "#1f5f8b"],
      },
    });

    grow(1800);
    map.easeTo({ pitch: 55, bearing: -20, zoom: 10.85, center: [11.57, 48.128], duration: 2600 });
  });

  // ---------- Pop-ups and selection ----------
  const popup = new maplibregl.Popup({ closeButton: false, offset: 12, maxWidth: "260px" });
  let selected = null;

  function districtPopup(d) {
    const box = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = d.name + " (#" + d.rank + " of " + districts.length + ")";
    box.appendChild(title);
    const lines = [
      money(d.price_sqm) + " per m² on average",
      "From " + money(d.cheapest_sqm) + " to " + money(d.dearest_sqm) + " per m²",
      "Typical sale: " + money(d.median_price) + " for " + d.median_area + " m²",
      d.count + " properties in the dataset",
    ];
    lines.forEach(function (text) {
      const line = document.createElement("div");
      line.textContent = text;
      box.appendChild(line);
    });
    return box;
  }

  function select(index, fly) {
    if (selected !== null) map.setFeatureState({ source: "columns", id: selected }, { selected: false });
    selected = index;
    map.setFeatureState({ source: "columns", id: index }, { selected: true });
    const d = districts[index];
    popup.setLngLat([d.lng, d.lat]).setDOMContent(districtPopup(d)).addTo(map);
    document.querySelectorAll("#district-list button").forEach(function (b) {
      b.classList.toggle("active", b.dataset.district === d.name);
    });
    if (fly) map.flyTo({ center: [d.lng, d.lat], zoom: 12.6, pitch: 60, duration: 1600 });
  }

  map.on("click", "columns", (e) => select(e.features[0].id, false));
  map.on("mouseenter", "columns", () => { map.getCanvas().style.cursor = "pointer"; });
  map.on("mouseleave", "columns", () => { map.getCanvas().style.cursor = ""; });

  map.on("click", "listings", function (e) {
    const p = e.features[0].properties;
    const box = document.createElement("div");
    const link = document.createElement("a");
    link.href = p.url;
    link.textContent = p.title;
    box.appendChild(link);
    box.appendChild(document.createElement("br"));
    box.appendChild(document.createTextNode(money(p.price)));
    popup.setLngLat(e.lngLat).setDOMContent(box).addTo(map);
  });

  document.querySelectorAll("#district-list button").forEach(function (button) {
    button.addEventListener("click", function () {
      select(districts.findIndex((d) => d.name === button.dataset.district), true);
    });
  });

  // ---------- Buttons ----------
  let rotating = false;
  function turn() {
    if (!rotating) return;
    map.rotateTo(map.getBearing() + 40, { duration: 4000, easing: (t) => t });
  }
  map.on("moveend", turn);

  const rotateButton = document.getElementById("toggle-rotate");
  rotateButton.addEventListener("click", function () {
    rotating = !rotating;
    rotateButton.textContent = rotating ? "Stop" : "Rotate";
    if (rotating) turn(); else map.stop();
  });

  const pitchButton = document.getElementById("toggle-pitch");
  pitchButton.addEventListener("click", function () {
    const flat = map.getPitch() > 5;
    map.easeTo({ pitch: flat ? 0 : 58, duration: 900 });
    pitchButton.textContent = flat ? "3D view" : "Flat view";
  });

  document.getElementById("toggle-listings").addEventListener("change", function (e) {
    map.setLayoutProperty("listings", "visibility", e.target.checked ? "visible" : "none");
  });
})();
