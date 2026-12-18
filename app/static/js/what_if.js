/*
 * "What if?" on the estimate page. The sliders and number fields stay in
 * step, and every change asks /estimate/api for a new estimate, 250 ms after
 * the last move. The price, the range and the "why this price?" chart are
 * then updated in place, so the bars slide to their new size instead of
 * jumping. Without JavaScript the form still works with the button.
 */
(function () {
  const form = document.getElementById("estimate-form");
  const result = document.getElementById("estimate-result");
  if (!form || !result || !document.getElementById("est-price")) return;

  const FEATURES = ["district", "property_type", "area_sqm", "rooms", "year_built"];
  const euro = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
  const money = (value) => "€ " + euro.format(value);
  const priceBox = document.getElementById("est-price");
  const sqmBox = document.getElementById("est-sqm");
  const rangeBox = document.getElementById("est-range");
  const explainBox = document.getElementById("est-explain");
  const note = document.getElementById("live-note");
  let timer = null;
  let shownPrice = null;

  // Slider -> number field and back
  form.querySelectorAll(".slider").forEach(function (slider) {
    const field = form.elements[slider.dataset.for];
    slider.addEventListener("input", function () {
      field.value = slider.value;
      field.dispatchEvent(new Event("input", { bubbles: true }));
    });
    field.addEventListener("input", function () {
      if (field.value !== "") slider.value = field.value;
    });
  });

  // Counts the big price up or down to the new value
  function animatePrice(target) {
    const from = shownPrice === null ? target : shownPrice;
    const started = performance.now();
    function frame(now) {
      const t = Math.min((now - started) / 450, 1);
      const eased = 1 - Math.pow(1 - t, 3);
      priceBox.textContent = money(Math.round((from + (target - from) * eased) / 1000) * 1000);
      if (t < 1) requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
    shownPrice = target;
  }

  // The same calculation as waterfall() in app/price_model.py
  function waterfall(explanation) {
    const totals = [explanation.start];
    explanation.steps.forEach((s) => totals.push(totals[totals.length - 1] + s.amount));
    const low = Math.min(...totals) * 0.85;
    const high = Math.max(...totals) * 1.02;
    const scale = (v) => ((v - low) / (high - low)) * 100;

    const rows = [{ label: "Starting point", value: "average per m² × size",
                    amount: explanation.start, kind: "start", left: 0, width: scale(totals[0]) }];
    explanation.steps.forEach(function (s, i) {
      const before = totals[i], after = totals[i + 1];
      rows.push({ label: s.label, value: s.value, amount: s.amount,
                  kind: s.amount >= 0 ? "up" : "down",
                  left: scale(Math.min(before, after)),
                  width: Math.max(Math.abs(scale(after) - scale(before)), 0.4) });
    });
    rows.push({ label: "Estimate", value: "", amount: totals[totals.length - 1],
                kind: "total", left: 0, width: scale(totals[totals.length - 1]) });
    return rows;
  }

  function amountText(row) {
    const sign = row.kind === "up" ? "+" : row.kind === "down" ? "−" : "";
    return sign + money(Math.abs(row.amount));
  }

  function drawExplanation(explanation) {
    let box = document.getElementById("explain");
    if (!box) {
      // First estimate without a page reload: build the empty chart once
      explainBox.innerHTML =
        '<div class="explain" id="explain"><h3>Why this price?</h3>' +
        '<p class="muted small"></p><div class="explain-rows"></div>' +
        '<p class="muted small">Amounts are rounded to € 100, so they can differ a little from the estimate.</p></div>';
      box = document.getElementById("explain");
    }
    const intro = box.querySelector("p");
    const start = document.createElement("span");
    start.className = "nowrap";
    start.textContent = money(explanation.start_per_sqm);
    intro.textContent = "How each feature moved the estimate, starting from the average " +
      "price per m² the model learned (";
    intro.append(start, ").");

    const list = box.querySelector(".explain-rows");
    const rows = waterfall(explanation);
    while (list.children.length < rows.length) {
      list.insertAdjacentHTML("beforeend",
        '<div class="explain-row"><span class="explain-label"></span>' +
        '<span class="explain-track"><i></i></span><span class="explain-amount"></span></div>');
    }
    rows.forEach(function (row, i) {
      const el = list.children[i];
      el.className = "explain-row explain-" + row.kind;
      const label = el.querySelector(".explain-label");
      label.textContent = row.label + " ";
      const value = document.createElement("em");
      value.textContent = row.value;
      label.appendChild(value);
      const bar = el.querySelector("i");
      bar.style.left = row.left.toFixed(1) + "%";
      bar.style.width = row.width.toFixed(1) + "%";
      el.querySelector(".explain-amount").textContent = amountText(row);
    });
  }

  // The same table as comparables_table() in templates/_macros.html
  function drawComparables(comparables, estimate) {
    const panel = document.getElementById("est-comparables");
    if (!panel) return;
    panel.hidden = false;
    panel.innerHTML =
      '<div class="comparables" id="comparables"><h3>Similar properties</h3>' +
      '<p class="muted small comparables-summary"></p>' +
      '<table class="table comparables-table"><thead><tr><th>Match</th><th>District</th>' +
      "<th>Type</th><th>Area</th><th>Rooms</th><th>Year</th><th>Price</th><th>Per m²</th>" +
      "</tr></thead><tbody></tbody></table></div>";

    const summary = panel.querySelector(".comparables-summary");
    const suggested = document.createElement("strong");
    suggested.className = "nowrap";
    suggested.textContent = money(comparables.suggested_price);
    summary.append("The " + comparables.rows.length + " most similar properties in the dataset cost " +
                   money(comparables.average_sqm) + " per m² on average, which suggests ",
                   suggested, " (AI estimate: " + money(estimate) + ").");
    if (comparables.rows[0].similarity < 50) {
      summary.insertAdjacentHTML("afterend", '<p class="small comparables-warning">No really close match ' +
        "in the dataset, so this comparison is only rough.</p>");
    }

    const body = panel.querySelector("tbody");
    comparables.rows.forEach(function (c) {
      const tr = document.createElement("tr");
      const match = document.createElement("span");
      match.className = "match";
      match.style.setProperty("--match", c.similarity + "%");
      match.textContent = c.similarity + "%";
      const first = document.createElement("td");
      first.appendChild(match);
      tr.appendChild(first);
      [c.district, c.property_type.charAt(0).toUpperCase() + c.property_type.slice(1),
       euro.format(c.area_sqm) + " m²", c.rooms, c.year_built,
       money(c.price), money(c.price_sqm)].forEach(function (value, i) {
        const td = document.createElement("td");
        if (i >= 5) td.className = "nowrap";
        td.textContent = value;
        tr.appendChild(td);
      });
      body.appendChild(tr);
    });
  }

  async function update() {
    const params = new URLSearchParams();
    for (const name of FEATURES) {
      const value = form.elements[name].value.trim();
      if (!value) return;
      params.append(name, value);
    }
    try {
      const response = await fetch(form.dataset.api + "?" + params.toString());
      const data = await response.json();
      if (!response.ok) {
        note.textContent = Object.values(data.errors).join(" ");
        note.classList.add("error");
        return;
      }
      note.classList.remove("error");
      note.textContent = "Updated live. Try moving a slider or picking another district.";
      animatePrice(data.estimated_price);
      sqmBox.textContent = "≈ " + money(data.per_sqm) + " per m²";
      if (data.range) {
        rangeBox.hidden = false;
        rangeBox.innerHTML = "Likely between <strong></strong> and <strong></strong>";
        rangeBox.children[0].textContent = money(data.range[0]);
        rangeBox.children[1].textContent = money(data.range[1]);
      }
      if (data.explanation) drawExplanation(data.explanation);
      if (data.comparables) drawComparables(data.comparables, data.estimated_price);
    } catch (error) {
      note.textContent = "Could not reach the server.";
    }
  }

  form.addEventListener("input", function (event) {
    if (!FEATURES.includes(event.target.name) && !event.target.classList.contains("slider")) return;
    clearTimeout(timer);
    timer = setTimeout(update, 250);
  });
  form.addEventListener("change", function (event) {
    if (event.target.tagName === "SELECT") update();
  });

  // Start from the price that the server already shows, if any
  const shown = priceBox.textContent.replace(/[^0-9]/g, "");
  if (shown) shownPrice = Number(shown);
})();
