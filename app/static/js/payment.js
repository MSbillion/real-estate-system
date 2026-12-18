// Monthly payment calculator on the details page; the formula is the same
// as monthly_payment() in app/finance.py.
(function () {
  const box = document.getElementById("payment");
  if (!box) return;
  const price = Number(box.dataset.price);
  const costs = JSON.parse(box.dataset.costs);          // [[name, percent], ...]
  const euro = (x) => "€ " + Math.round(x).toLocaleString("en-US");
  const input = (id) => document.getElementById(id);

  function monthlyPayment(loan, yearlyRate, years) {
    const months = years * 12;
    const rate = yearlyRate / 100 / 12;
    if (loan <= 0) return 0;
    if (rate === 0) return loan / months;
    return loan * rate / (1 - Math.pow(1 + rate, -months));
  }

  function update() {
    const deposit = Number(input("pay-deposit").value);
    const rate = Number(input("pay-rate").value);
    const years = Number(input("pay-years").value);
    input("pay-deposit-out").textContent = deposit + "%";
    input("pay-rate-out").textContent = rate.toFixed(1) + "%";
    input("pay-years-out").textContent = years + " years";

    const loan = price * (1 - deposit / 100);
    const monthly = monthlyPayment(loan, rate, years);
    let extra = 0;
    costs.forEach(([, percent], i) => {
      const amount = price * percent / 100;
      extra += amount;
      input("pay-cost-" + i).textContent = euro(amount);
    });
    input("pay-monthly").textContent = euro(monthly);
    input("pay-loan").textContent = euro(loan);
    input("pay-interest").textContent = euro(monthly * years * 12 - loan);
    input("pay-cash").textContent = euro(price - loan + extra);
  }

  ["pay-deposit", "pay-rate", "pay-years"].forEach((id) => input(id).addEventListener("input", update));
})();
