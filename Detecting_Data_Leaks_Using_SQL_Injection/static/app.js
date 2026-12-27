const $ = id => document.getElementById(id);
let code = "";  // kept in memory only
const say = text => $("message").textContent = text;
async function api(path, data) {
  const headers = {"Content-Type": "application/json", "Authorization": "Capability " + code};
  const options = data ? {method: "POST", headers, body: JSON.stringify(data)} : {headers};
  const res = await fetch(path, options);
  const out = await res.json().catch(() => ({error: "Unreadable server reply."}));
  if (!res.ok) throw new Error(out.error);
  return out;
}
function show(items) {
  $("list").replaceChildren(...items.map(t => {
    const li = document.createElement("li");
    li.textContent = t;
    return li;
  }));
}
const on = (id, task) => $(id).onclick = () => task().catch(e => say(e.message));
const pick = (...ids) => Object.fromEntries(ids.map(i => [i, $(i).value]));
on("register", async () => say((await api("/api/register", pick("username", "email", "password"))).message));
on("login", async () => {
  code = (await api("/api/login", pick("username", "password"))).capability;
  $("password").value = "";
  show((await api("/api/notes")).notes);
  say("Logged in for 15 minutes.");
});
on("logout", async () => { say((await api("/api/logout", {})).message); code = ""; show([]); });
on("save", async () => {
  say((await api("/api/notes", pick("content"))).message);
  $("content").value = "";
  show((await api("/api/notes")).notes);
});
on("audit", async () => show((await api("/api/audit")).events.map(
  e => `${new Date(e.at * 1000).toLocaleString()} | ${e.kind} | ${e.ip} | ${e.detail}`)));
