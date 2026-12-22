const RATE = 30; // rupees per km (sample value)
const STOPS = { "Stop A": 12, "Stop B": 20, "Stop C": 30 }; // km on one route
const OTHERS = [
  { name: "Asha", km: 30, bags: 1 },
  { name: "Ravi", km: 30, bags: 1 },
];
const BOOT_SPACE = 4;

const stopInput = document.querySelector("#stop");
const bagsInput = document.querySelector("#bags");
const result = document.querySelector("#result");

// Each stretch of road is split among the people still in the cab.
function splitFare(riders) {
  const sorted = [...riders].sort((a, b) => a.km - b.km);
  const shares = {};
  let paid = 0;
  let last = 0;
  sorted.forEach((r, i) => {
    paid += ((r.km - last) * RATE) / (sorted.length - i);
    last = r.km;
    shares[r.name] = Math.round(paid);
  });
  return shares;
}

function render() {
  const km = STOPS[stopInput.value];
  const bags = Math.max(0, Number(bagsInput.value));
  const riders = [...OTHERS, { name: "You", km, bags }];
  const totalBags = riders.reduce((sum, r) => sum + r.bags, 0);

  if (totalBags > BOOT_SPACE) {
    result.textContent = `This group has ${totalBags} bags and the cab holds ${BOOT_SPACE}. Reduce bags or find another group.`;
    return;
  }

  const shares = splitFare(riders);
  result.innerHTML = `
    <h2>You pay ₹${shares.You}</h2>
    <p>Riding alone would cost ₹${km * RATE}.</p>
    <ul>${riders.map((r) => `<li><span>${r.name}, ${r.km} km</span><span>₹${shares[r.name]}</span></li>`).join("")}</ul>
  `;
}

Object.keys(STOPS).forEach((name) => stopInput.add(new Option(name, name)));
stopInput.value = "Stop C";
stopInput.addEventListener("change", render);
bagsInput.addEventListener("input", render);
render();
