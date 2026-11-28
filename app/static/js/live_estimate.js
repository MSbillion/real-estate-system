/*
 * Live AI estimate on the add/edit listing form (report, FR-11).
 *
 * Whenever the agent changes one of the five model features, this script
 * asks the server for a prediction (GET /estimate/api?...) and shows it next
 * to the form. It waits 400 ms after the last key press ("debounce") so the
 * server is not called on every single keystroke.
 */
(function () {
  const form = document.getElementById("property-form");
  const output = document.getElementById("live-estimate");
  const note = document.getElementById("live-estimate-note");
  if (!form || !output) return;

  const FEATURES = ["district", "property_type", "area_sqm", "rooms", "year_built"];
  const euro = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
  let timer = null;

  async function updateEstimate() {
    const params = new URLSearchParams();
    for (const name of FEATURES) {
      const value = form.elements[name].value.trim();
      if (!value) return;                 // wait until all five are filled in
      params.append(name, value);
    }
    try {
      const response = await fetch(output.dataset.api + "?" + params.toString());
      const data = await response.json();
      if (response.ok) {
        output.textContent = "€ " + euro.format(data.estimated_price);
        note.textContent = "Based on the trained model. Use it as a reference for the asking price.";
      } else {
        output.textContent = "-";
        note.textContent = Object.values(data.errors).join(" ");
      }
    } catch (error) {
      note.textContent = "Could not reach the server.";
    }
  }

  form.addEventListener("input", function (event) {
    if (!FEATURES.includes(event.target.name)) return;
    clearTimeout(timer);
    timer = setTimeout(updateEstimate, 400);
  });

  updateEstimate();   // edit form: show the estimate for the current values
})();
