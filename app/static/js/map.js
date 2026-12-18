/*
 * Listings map (Leaflet + OpenStreetMap). The points come from the server as
 * JSON in data-points. Each one is a small price tag coloured by the price
 * check (FR-11): red above the estimate, green below, grey in line.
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

  // 940000 -> "€940k", 1250000 -> "€1.25M", short enough for a tag on the map
  function shortPrice(value) {
    if (value >= 1000000) return "€" + (value / 1000000).toFixed(2).replace(/\.?0+$/, "") + "M";
    return "€" + Math.round(value / 1000) + "k";
  }

  const markers = points.map(function (p) {
    const icon = L.divIcon({
      className: "",
      html: '<span class="price-tag price-tag-' + (p.position || "none") + '">' +
            shortPrice(p.price) + "</span>",
      iconSize: null,
    });
    const marker = L.marker([p.lat, p.lng], { icon: icon, riseOnHover: true }).addTo(map);
    marker.bindPopup(
      "<strong>" + escapeHtml(p.title) + "</strong><br>" +
      escapeHtml(p.district) + " · " + escapeHtml(p.status) + "<br>" +
      "Asking € " + euro.format(p.price) + "<br>" +
      (p.estimate ? "AI estimate € " + euro.format(p.estimate) + "<br>" : "") +
      '<span style="color:' + (colours[p.position] || "#1f5f8b") + '">' + label(p) + "</span><br>" +
      '<a href="' + p.url + '">View details and why this price</a>'
    );
    return marker;
  });

  if (markers.length) {
    map.fitBounds(L.featureGroup(markers).getBounds().pad(0.2));
  }
})();
