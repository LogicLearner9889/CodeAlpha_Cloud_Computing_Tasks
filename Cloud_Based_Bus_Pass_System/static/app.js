const $ = id => document.getElementById(id);
let token = "";
const ids = {};  // one request id per trip until the booking succeeds
const say = t => $("message").textContent = t;
const fields = (...n) => Object.fromEntries(n.map(i => [i, $(i).value]));
async function api(path, data) {
  const headers = {"Content-Type": "application/json", "Authorization": "Bearer " + token};
  const res = await fetch(path, data ? {method: "POST", headers, body: JSON.stringify(data)} : {headers});
  const out = await res.json().catch(() => ({error: "The server did not reply properly."}));
  if (!res.ok) throw new Error(out.error);
  return out;
}
function add(parent, tag, text) {
  const el = document.createElement(tag);
  el.textContent = text || "";
  parent.append(el);
  return el;
}
const run = task => task().catch(e => say(e.message));
async function loadTrips() {
  const {trips} = await api("/api/trips");
  $("trips").replaceChildren();
  for (const t of trips) {
    const card = add($("trips"), "article");
    add(card, "p", `${t.route}, ${t.departs.replace("T", " ")}. Rs ${t.fare}. Seats left: ${t.left}`);
    const button = add(card, "button", "Book seat");
    button.disabled = t.left < 1;
    button.onclick = () => run(async () => {
      button.disabled = true;
      try {
        ids[t.id] ||= crypto.randomUUID();
        const p = await api("/api/bookings", {trip_id: t.id, request_id: ids[t.id]});
        delete ids[t.id];
        say(`Booked seat ${p.seat}.`);
        await loadPasses();
        await loadTrips();
      } finally { button.disabled = false; }
    });
  }
}
async function loadPasses() {
  const {passes} = await api("/api/passes");
  $("passes").replaceChildren();
  for (const p of passes) {
    const card = add($("passes"), "article");
    add(card, "p", `${p.passenger}, seat ${p.seat}. ${p.trip}. Rs ${p.price}. ${p.status}`);
    add(card, "img").src = p.qr;
    add(card, "p", p.code);
  }
}
for (const [id, task] of Object.entries({
  register: async () => say((await api("/api/register", fields("name", "email", "password"))).message),
  login: async () => {
    token = (await api("/api/login", fields("email", "password"))).token;
    $("password").value = "";
    say("Logged in.");
    await loadPasses();
  },
  verify: async () => say((await api("/api/verify", fields("code"))).message)
})) $(id).onclick = () => run(task);
run(loadTrips);
