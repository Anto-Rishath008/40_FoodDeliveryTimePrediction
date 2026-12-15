"use strict";
const el = id => document.getElementById(id);
const form = el("form");
const pct = n => (100 * n).toFixed(1) + "%";
const local = stamp => new Date(Date.parse(stamp) + 330 * 60000).toISOString().slice(0, 19);
const show = (value, unit) => value == null ? "Unknown" : value.toFixed(1) + unit;
let examples, score, active, initial, revision = 0;

function page() {
  const view = location.hash === "#results" ? "results" : "quote";
  for (const id of ["quote", "results"]) el(id).hidden = id !== view;
  for (const link of document.querySelectorAll("nav a")) {
    if (link.hash === "#" + view) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
}
window.addEventListener("hashchange", page);
page();

async function api(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) {
    if (response.status === 422) {
      const {detail} = await response.json();
      throw new Error(detail.map(e => e.loc.slice(1).join(" ") + " " + e.msg).join(" • "));
    }
    throw new Error("Service unavailable. Check /health and try again.");
  }
  return response.json();
}

function clearResult(message) {
  revision++;
  el("eta").textContent = "—";
  el("status").textContent = message;
  el("delta").textContent = "";
  el("history").replaceChildren();
  el("variations").replaceChildren();
  el("sensitivity").hidden = true;
  el("until").textContent = "";
  el("notice").hidden = el("error").hidden = true;
  el("submit").disabled = false;
}

function fail(error) {
  clearResult("Estimate unavailable");
  el("error").textContent = error.message;
  el("error").hidden = false;
  el("error").scrollIntoView({block:"nearest"});
}

function rider() {
  const assigned = Boolean(form.elements.vehicle.value);
  for (const key of ["active_orders", "rating"]) {
    form.elements[key].disabled = !assigned;
    if (!assigned) form.elements[key].value = "";
  }
  form.elements.active_orders.required = assigned;
}

function loadExample(i) {
  if (!examples) return;
  active = i;
  initial = null;
  for (const [key, value] of Object.entries(examples[i].quote)) {
    form.elements[key].value = key === "accepted_at" ? local(value) : value ?? "";
  }
  Array.from(el("cases").children).forEach((b, k) => b.setAttribute("aria-pressed", k === i));
  rider();
  predict(true);
}

function display(result, reset) {
  const {predicted_delivery_minutes: minutes, history:h, warnings} = result;
  if (reset) initial = minutes;
  el("status").textContent = reset ? "Replayed estimate" : "Scenario estimate";
  el("eta").textContent = minutes.toFixed(2);
  const diff = minutes - initial;
  el("delta").textContent = reset ? "Synthetic order #" + examples[active].order_id + " · Point estimate" :
    initial == null ? "No reference estimate" :
    (diff > 0 ? "+" : "") + diff.toFixed(2) + " min vs. " + examples[active].label.toLowerCase();
  const prior = (h.arrivals_60 - h.arrivals_15) / 3;
  for (const [label, value] of [
    ["Zone arrivals · last 15 min", h.arrivals_15],
    ["Previous 45 min · per 15 min", prior.toFixed(1)],
    ["Zone prep · last hour", show(h.recent_prep, " min")],
    ["Heavy or gridlocked · reported", h.busy_share == null ? "Unknown" : pct(h.busy_share)],
    ["Merchant orders · 7 days", h.merchant_volume],
    ["Merchant prep · 7 days", show(h.usual_prep, " min")]
  ]) {
    const dt = document.createElement("dt"), dd = document.createElement("dd");
    dt.textContent = label;
    dd.textContent = value;
    el("history").append(dt, dd);
  }
  el("until").textContent = "Arrivals complete before " + local(h.complete_before).replace("T", " ") + " IST.";
  const labels = {distance_km:"distance (km)", prep_minutes:"prep (min)", rating:"rating",
    active_orders:"active orders", arrivals_15:"15-min arrivals", arrivals_60:"hourly arrivals",
    recent_prep:"zone prep (min)", busy_share:"busy share", usual_prep:"merchant prep (min)",
    merchant_volume:"merchant orders"};
  const limits = Object.entries(result.outside_fit_range).map(([key, [lo, hi]]) =>
    (labels[key] || key) + " " + lo + "–" + hi).join(", ");
  const notes = {
    outside_fit_range: "Check before quoting. Inputs fall outside the observed training ranges for " +
      limits + ". The estimate may stop changing at extremes.",
    festival_shift: "Festival conditions. In the sealed festival week, " + pct(score.festival.under_by_over_10) +
      " arrived over ten minutes late. Review demand before promising a time.",
    missing_snapshots: "Some inputs are missing. Confirm the quote and rider assignment.",
    cold_zone: "No zone arrivals in the past hour.",
    cold_merchant: "No merchant orders in the past week.",
    historical_replay: "Training period. The model may have seen these outcomes.",
    incomplete_lookback: "The full seven-day window is unavailable.",
    stale_history: "Incomplete history. Ingest earlier arrivals before relying on this estimate.",
    outside_evaluation: "Beyond the evaluated dates. Accuracy is unknown."
  };
  el("notice").textContent = warnings.map(w => notes[w] || w).join(" ");
  el("notice").hidden = !warnings.length;
  const fields = {
    distance_km: v => "Trip shortened to " + v + " km",
    prep_minutes: v => "Prep quote reduced to " + v + " min",
    active_orders: v => "Rider workload reduced to " + v
  };
  for (const {field, value, change_minutes} of result.scenarios ?? []) {
    const dt = document.createElement("dt"), dd = document.createElement("dd");
    dt.textContent = fields[field](value);
    dd.textContent = Math.abs(change_minutes) < .005 ? "≈ 0 min" :
        (change_minutes > 0 ? "+" : "") + change_minutes.toFixed(2) + " min";
    el("variations").append(dt, dd);
  }
  el("sensitivity").hidden = !el("variations").childElementCount;
}

async function predict(reset) {
  clearResult("Estimating…");
  const current = revision;
  el("submit").disabled = true;
  const body = {};
  for (const field of form.elements) {
    if (!field.name) continue;
    body[field.name] = field.value === "" ? null : field.type === "number" ? field.valueAsNumber : field.value;
  }
  body.accepted_at += "+05:30";
  try {
    const result = await api("/predict?explain=true", {method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify(body)});
    if (current !== revision) return;
    display(result, reset);
    el("submit").disabled = false;
    if (!reset && window.innerWidth <= 720) el("status").scrollIntoView({block:"center"});
  } catch (error) {
    if (current === revision) fail(error);
  }
}

form.addEventListener("submit", event => { event.preventDefault(); predict(false); });
form.addEventListener("input", () => { rider(); clearResult("Updated · estimate again"); });
el("reset").onclick = () => loadExample(active);

function draw(days, festival) {
  const svg = el("plot"), dates = Object.keys(days), select = el("date");
  const series = [["median", "Median", "#865411"], ["ridge", "Ridge", "#5751a4"], ["mae", "Model", "#006655"]];
  const x = i => 42 + i * 27;
  const max = Math.ceil(Math.max(...Object.values(days).map(d => d.median)) / 5) * 5;
  const y = n => 178 - n * 163 / max;
  function shape(name, props, value = "") {
    const node = document.createElementNS("http://www.w3.org/2000/svg", name);
    for (const [key, attr] of Object.entries(props)) node.setAttribute(key, attr);
    node.textContent = value;
    svg.append(node);
    return node;
  }
  shape("rect", {x:x(festival[0]) - 13.5, y:10, width:27 * (festival[1]-festival[0]), height:168, fill:"#fff0d0"});
  for (let n = 0; n <= max; n += 5) {
    shape("text", {x:1, y:y(n)+5, fill:"#43565a"}, n);
    shape("line", {x1:30, x2:790, y1:y(n), y2:y(n), stroke:"#d4dfdb"});
  }
  dates.forEach((date, i) => {
    const label = new Date(date).toLocaleDateString("en-GB", {day:"numeric",month:"short",timeZone:"UTC"});
    select.add(new Option(label, i));
    if (i % 7 === 0 || i === 27) shape("text", {x:x(i), y:202, "text-anchor":"middle", fill:"#43565a"}, label);
  });
  for (const [key, , color] of series) {
    shape("polyline", {points:dates.map((d,i) => x(i)+","+y(days[d][key])).join(" "), fill:"none",
      stroke:color, "stroke-width":key === "mae" ? 3.5 : 2, "stroke-dasharray":key === "ridge" ? "6 3" : "none"});
  }
  const cursor = shape("line", {y1:10, y2:178, stroke:"#223b48"});
  function inspect(i) {
    select.value = i;
    cursor.setAttribute("x1", x(i));
    cursor.setAttribute("x2", x(i));
    el("readout").replaceChildren();
    const day = days[dates[i]];
    el("day").textContent = day.n.toLocaleString("en-US") + " orders · " +
      (100 * day.under_by_over_10).toFixed(2) + "% over 10 min late · " +
      day.signed.toFixed(2) + " min mean bias";
    for (const [key, label, color] of series) {
      const span = document.createElement("span");
      span.style.color = color;
      span.textContent = label + " " + days[dates[i]][key].toFixed(2);
      el("readout").append(span);
    }
  }
  select.onchange = () => inspect(+select.value);
  svg.onpointermove = svg.onclick = event => {
    const pt = new DOMPoint(event.clientX,event.clientY).matrixTransform(svg.getScreenCTM().inverse());
    inspect(Math.max(0, Math.min(27, Math.round((pt.x - 42) / 27))));
  };
  inspect(dates.reduce((worst,d,i) => days[d].mae > days[dates[worst]].mae ? i : worst, 0));
}

async function start() {
  const [cases, report, version] = await Promise.all([api("/ui/cases.json"), api("/evaluation"), api("/version")]);
  examples = cases;
  score = report.score;
  el("version").textContent = "Commit " + version.commit_sha.slice(0,7) + " · Model " + version.model_version.slice(0,8);
  for (const [name, label] of [["ordinary","Ordinary"],["festival","Festival"],["overall","All"]]) {
    const s = score[name], row = el("scores").insertRow();
    for (const item of [label,s.n.toLocaleString("en-US"),s.median.toFixed(3),s.ridge.toFixed(3),
      s.mae.toFixed(3),s.signed.toFixed(2),pct(s.under_by_over_10)]) {
      const cell = row.insertCell();
      cell.textContent = item;
      cell.dataset.label = document.querySelectorAll("thead th")[cell.cellIndex].textContent;
    }
  }
  draw(score.daily, report.festival);
  const o = score.ordinary, f = score.festival, p = report.drivers;
  el("risk").textContent = "Daily demand rose from " + Math.round(o.orders_per_day) + " to " +
    Math.round(f.orders_per_day) + " orders. Gridlock readings rose from " + pct(o.gridlock) + " to " +
    pct(f.gridlock) + " of orders. The model underestimated by " + (-f.signed).toFixed(2) +
    " minutes on average during this single event. Check zone load and kitchen quotes before dispatch.";
  el("drivers").textContent = "Shuffling one signal at a time raised MAE most for distance (+" +
    p.distance_km.toFixed(2) + " min), quoted prep (+" + p.prep_minutes.toFixed(2) +
    ") and zone history (+" + p.zone_history.toFixed(2) +
    "). These are measures of reliance on 20,000 development quotes. They cannot establish causation.";
  cases.forEach(({label}, i) => {
    const button = document.createElement("button");
    button.textContent = label;
    button.onclick = () => loadExample(i);
    el("cases").append(button);
  });
  loadExample(1);
}
start().catch(error => {
  fail(error);
  el("reset").disabled = el("submit").disabled = true;
  el("error").textContent += " Reload the page after recovery.";
});
