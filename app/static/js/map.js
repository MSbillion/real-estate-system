/*
 * Listings map (Leaflet + OpenStreetMap). The points come from the server as
 * JSON in data-points, coloured by the price check (FR-11).
 */
(function () {
  const box = document.getElementById("map");
  // Without internet Leaflet does not load, and the fallback message stays
  if (!box || typeof L === "undefined") return;

  const points = JSON.parse(box.dataset.points);
  box.innerHTML = "";
  const map = L.map(box).setView([48.137, 11.575], 12);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 18,
    attribution: "© OpenStreetMap contributors",
  }).addTo(map);

  const colours = { high: "#b3261e", low: "#0f8a5f", fair: "#5f6b7a" };
  const euro = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });

  function label(p) {
    if (p.position === "high") return p.diff + "% above estimate";
    if (p.position === "low") return -p.diff + "% below estimate";
    if (p.position === "fair") return "In line with estimate";
    return "No estimate yet";
  }

  function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
  }

  const markers = points.map(function (p) {
    const marker = L.circleMarker([p.lat, p.lng], {
      radius: 9,
      color: "#ffffff",
      weight: 2,
      fillColor: colours[p.position] || "#1f5f8b",
      fillOpacity: 0.9,
    }).addTo(map);
    marker.bindPopup(
      "<strong>" + escapeHtml(p.title) + "</strong><br>" +
      escapeHtml(p.district) + " · " + escapeHtml(p.status) + "<br>" +
      "€ " + euro.format(p.price) +
      (p.estimate ? " (AI: € " + euro.format(p.estimate) + ")" : "") + "<br>" +
      label(p) + "<br>" +
      '<a href="' + p.url + '">View details</a>'
    );
    return marker;
  });

  if (markers.length) {
    map.fitBounds(L.featureGroup(markers).getBounds().pad(0.2));
  }
})();
