// Saves a listing without reloading the page. Without JavaScript the
// heart is a normal form and the page reloads instead.
document.addEventListener("submit", async (event) => {
  const form = event.target;
  if (!form.classList.contains("save-form")) return;
  event.preventDefault();
  const button = form.querySelector("button");
  try {
    const response = await fetch(form.action, {
      method: "POST", headers: { "X-Requested-With": "fetch" },
    });
    if (!response.ok) throw new Error(response.status);
    const result = await response.json();
    button.classList.toggle("is-saved", result.saved);
    button.setAttribute("aria-pressed", result.saved);
    const text = button.querySelector("span");
    if (text) text.textContent = result.saved ? "Saved" : "Save";
    const counter = document.getElementById("saved-count");
    if (counter) {
      counter.textContent = result.count;
      counter.hidden = result.count === 0;
    }
  } catch (error) {
    form.submit();                    // fall back to the normal form
  }
});
