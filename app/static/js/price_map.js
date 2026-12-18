/*
 * 3D price map (MapLibre GL on an OpenStreetMap vector map). Every district
 * of the dataset is drawn in its real shape and raised by its average price
 * per m², so the expensive centre stands out at once. The shapes come from
 * static/data/munich_districts.geojson (scripts/build_district_shapes.py).
 * When the page opens the districts rise out of the ground while the camera
 * tilts into 3D; close up, the buildings of the city are shown in 3D too.
 */
(function () {
  const box = document.getElementById("price-map");
  // Without internet MapLibre does not load, and the fallback message stays
  if (!box || typeof maplibregl === "undefined") return;

  const districts = JSON.parse(box.dataset.districts);
  const listings = JSON.parse(box.dataset.listings);
  if (!districts.length) return;
  box.innerHTML = "";

  const byName = {};
  districts.forEach((d) => { byName[d.name] = d; });
  const euro = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
  const money = (value) => "€ " + euro.format(value);
  const prices = districts.map((d) => d.price_sqm);
  const lowest = Math.min(...prices);
  const highest = Math.max(...prices);
  const colour = ["interpolate", ["linear"], ["get", "price"],
                  lowest, "#2a9d8f", (lowest + highest) / 2, "#e9c46a", highest, "#d1495b"];

  // Height in metres: the cheapest district still gets a low block and the
  // dearest one 2 km, so the differences are easy to see
  const height = (p) => 150 + ((p - lowest) / (highest - lowest)) * 1850;

  const map = new maplibregl.Map({
    container: box,
    style: "https://tiles.openfreemap.org/styles/positron",
    center: [11.565, 48.14],
    zoom: 10.6,
    pitch: 0,
    maxPitch: 75,
    attributionControl: { compact: true },
  });
  map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "top-right");
  map.addControl(new maplibregl.FullscreenControl(), "top-right");

  // Close up, tall blocks lean over their neighbours in the perspective, so
  // they become lower as the map zooms in (to 30% at zoom 13.5)
  function heightAt(share) {
    return ["interpolate", ["linear"], ["zoom"],
            11.5, ["*", ["get", "height"], share],
            13.5, ["*", ["get", "height"], share * 0.3]];
  }

  // Raises the districts from 0 to full height
  function grow(duration) {
    const started = performance.now();
    function frame(now) {
      const t = Math.min((now - started) / duration, 1);
      const eased = 1 - Math.pow(1 - t, 3);
      ["districts-3d", "districts-hover", "districts-selected"].forEach(function (layer) {
        map.setPaintProperty(layer, "fill-extrusion-height", heightAt(eased));
      });
      if (t < 1) requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }

  map.on("load", async function () {
    const shapes = await fetch(box.dataset.shapes).then((r) => r.json());
    // Put the dataset figures into each shape, so the map can style by them
    shapes.features.forEach(function (f) {
      const d = byName[f.properties.district];
      if (d) {
        f.properties.price = d.price_sqm;
        f.properties.height = height(d.price_sqm);
      }
    });

    map.addSource("districts", { type: "geojson", data: shapes });

    // City districts that are not in the dataset: flat and grey
    map.addLayer({
      id: "districts-none",
      type: "fill",
      source: "districts",
      filter: ["!", ["has", "price"]],
      paint: { "fill-color": "#cfd5dc", "fill-opacity": 0.35 },
    });
    map.addLayer({
      id: "districts-3d",
      type: "fill-extrusion",
      source: "districts",
      filter: ["has", "price"],
      paint: {
        "fill-extrusion-color": colour,
        "fill-extrusion-height": 0,
        // Fades when zoomed in, so the 3D buildings inside can be seen
        "fill-extrusion-opacity": ["interpolate", ["linear"], ["zoom"], 12.5, 0.85, 14.5, 0.3],
        "fill-extrusion-vertical-gradient": true,
      },
    });
    // Hover and selection are drawn as copies on top, shown with a filter
    [["districts-hover", "#f4a261"], ["districts-selected", "#1f5f8b"]].forEach(function ([id, fill]) {
      map.addLayer({
        id: id,
        type: "fill-extrusion",
        source: "districts",
        filter: ["==", ["get", "district"], ""],
        paint: {
          "fill-extrusion-color": fill,
          "fill-extrusion-height": 0,
          "fill-extrusion-opacity": ["interpolate", ["linear"], ["zoom"], 12.5, 0.9, 14.5, 0.35],
        },
      });
    });
    map.addLayer({
      id: "districts-outline",
      type: "line",
      source: "districts",
      paint: { "line-color": "#ffffff", "line-width": 1.2, "line-opacity": 0.8 },
    });

    // Real buildings in 3D when zoomed in close (from the vector map's data)
    map.addLayer({
      id: "buildings-3d",
      type: "fill-extrusion",
      source: "openmaptiles",
      "source-layer": "building",
      minzoom: 13.5,
      paint: {
        "fill-extrusion-color": "#d9dee4",
        "fill-extrusion-height": ["coalesce", ["get", "render_height"], 10],
        "fill-extrusion-base": ["coalesce", ["get", "render_min_height"], 0],
        "fill-extrusion-opacity": 0.75,
      },
    });

    // Name and price on top of each district
    map.addSource("labels", {
      type: "geojson",
      data: {
        type: "FeatureCollection",
        features: districts.map((d) => ({
          type: "Feature",
          properties: { text: d.name + "\n" + money(d.price_sqm) + "/m²" },
          geometry: { type: "Point", coordinates: [d.lng, d.lat] },
        })),
      },
    });
    map.addLayer({
      id: "labels",
      type: "symbol",
      source: "labels",
      layout: {
        "text-field": ["get", "text"],
        "text-font": ["Noto Sans Bold"],
        "text-size": 12,
        "text-allow-overlap": true,
      },
      paint: { "text-color": "#1d2430", "text-halo-color": "#ffffff", "text-halo-width": 1.6 },
    });

    map.addSource("listings", {
      type: "geojson",
      data: {
        type: "FeatureCollection",
        features: listings.map((p) => ({
          type: "Feature",
          properties: { title: p.title, price: p.price, position: p.position || "none", url: p.url },
          geometry: { type: "Point", coordinates: [p.lng, p.lat] },
        })),
      },
    });
    map.addLayer({
      id: "listings",
      type: "circle",
      source: "listings",
      layout: { visibility: "none" },
      paint: {
        "circle-radius": 7,
        "circle-stroke-width": 2,
        "circle-stroke-color": "#ffffff",
        "circle-color": ["match", ["get", "position"],
          "high", "#b3261e", "low", "#0f8a5f", "fair", "#5f6b7a", "#1f5f8b"],
      },
    });

    grow(2000);
    map.easeTo({ pitch: 55, bearing: -18, zoom: 11, center: [11.565, 48.128], duration: 2800 });
  });

  // ---------- Hover, pop-ups and selection ----------
  const popup = new maplibregl.Popup({ closeButton: false, offset: 10, maxWidth: "270px" });
  let hovered = null;
  let selected = null;

  function districtPopup(d) {
    const content = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = d.name + " (#" + d.rank + " of " + districts.length + ")";
    content.appendChild(title);
    [money(d.price_sqm) + " per m² on average",
     "From " + money(d.cheapest_sqm) + " to " + money(d.dearest_sqm) + " per m²",
     "Typical sale: " + money(d.median_price) + " for " + d.median_area + " m²",
     d.count + " properties in the dataset"].forEach(function (text) {
      const line = document.createElement("div");
      line.textContent = text;
      content.appendChild(line);
    });
    return content;
  }

  // Shows the copy layer for one district (all of its shapes), or none.
  // The normal layer then leaves those shapes out: two blocks in exactly the
  // same place would flicker into each other.
  const shown = { "districts-hover": "", "districts-selected": "" };
  function highlight(layer, name) {
    shown[layer] = name || "";
    map.setFilter(layer, ["==", ["get", "district"], shown[layer]]);
    map.setFilter("districts-3d", ["all", ["has", "price"],
      ["!=", ["get", "district"], shown["districts-hover"]],
      ["!=", ["get", "district"], shown["districts-selected"]]]);
  }

  map.on("mousemove", "districts-3d", function (e) {
    const feature = e.features[0];
    if (hovered !== feature.properties.district) {
      hovered = feature.properties.district;
      highlight("districts-hover", hovered === selected ? null : hovered);
    }
    map.getCanvas().style.cursor = "pointer";
    popup.setLngLat(e.lngLat).setDOMContent(districtPopup(byName[feature.properties.district])).addTo(map);
  });
  map.on("mouseleave", "districts-3d", function () {
    highlight("districts-hover", null);
    hovered = null;
    map.getCanvas().style.cursor = "";
    if (selected === null) popup.remove();
  });

  function select(name, fly) {
    const d = byName[name];
    selected = name;
    highlight("districts-selected", name);
    highlight("districts-hover", null);
    popup.setLngLat([d.lng, d.lat]).setDOMContent(districtPopup(d)).addTo(map);
    document.querySelectorAll("#district-list button").forEach(function (b) {
      b.classList.toggle("active", b.dataset.district === name);
    });
    // From the south and not too steep, so the chosen district is not hidden behind another
    if (fly) map.flyTo({ center: [d.lng, d.lat - 0.012], zoom: 12.3, pitch: 45, bearing: -10, duration: 2000 });
  }

  function clearSelection() {
    selected = null;
    highlight("districts-selected", null);
  }

  map.on("click", "districts-3d", (e) => select(e.features[0].properties.district, true));

  map.on("click", "listings", function (e) {
    const p = e.features[0].properties;
    const content = document.createElement("div");
    const link = document.createElement("a");
    link.href = p.url;
    link.textContent = p.title;
    content.append(link, document.createElement("br"), document.createTextNode(money(p.price)));
    popup.setLngLat(e.lngLat).setDOMContent(content).addTo(map);
  });

  document.querySelectorAll("#district-list button").forEach(function (button) {
    button.addEventListener("click", () => select(button.dataset.district, true));
  });

  // ---------- Buttons ----------
  let rotating = false;
  function turn() {
    if (rotating) map.rotateTo(map.getBearing() + 40, { duration: 4000, easing: (t) => t });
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
    map.easeTo({ pitch: flat ? 0 : 55, duration: 900 });
    pitchButton.textContent = flat ? "3D view" : "Flat view";
  });

  document.getElementById("reset-view").addEventListener("click", function () {
    clearSelection();
    popup.remove();
    document.querySelectorAll("#district-list button").forEach((b) => b.classList.remove("active"));
    map.flyTo({ center: [11.565, 48.128], zoom: 11, pitch: 55, bearing: -18, duration: 1600 });
  });

  document.getElementById("toggle-listings").addEventListener("change", function (e) {
    map.setLayoutProperty("listings", "visibility", e.target.checked ? "visible" : "none");
  });
})();
