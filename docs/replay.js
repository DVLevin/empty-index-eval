"use strict";
const byId = (id) => document.getElementById(id);
const size = byId("size");
const historyOn = byId("history");
const sheets = Array.from({ length: 10 }, (_, i) => {
  const page = document.createElementNS("http://www.w3.org/2000/svg", "use");
  page.setAttribute("href", "#sheet");
  page.setAttribute("y", 224 - 16 * i);
  byId("sheets").append(page);
  return page;
});
function replay() {
  const n = Number(size.value);
  const [whole, evidence] =
    trials.scores[historyOn.checked ? "stale" : "fresh"][n];
  byId("count").textContent = n + " of 10";
  byId("leaky").textContent = whole + "/20";
  byId("earned").textContent = evidence + "/20";
  byId("empty").textContent = n ? "Empty the index" : "Restore all 10";
  sheets.forEach((sheet, i) => {
    sheet.classList.toggle("gone", i >= n);
    sheet.classList.toggle("top", i === n - 1);
  });
  const missing = whole - evidence;
  byId("verdict").textContent = !historyOn.checked
    ? "With history cleared, both scores track the index. Turn history on while documents are missing."
    : n === 10
      ? "Both graders give full credit. Empty the index to see which one notices."
      : n === 0
        ? "Zero documents. Still 20/20. The first grader found every answer in old messages. Clear the chat history to prove it."
        : "Old messages earned " +
          missing +
          " extra points. Only " +
          evidence +
          " of the 20 facts came from the expected documents.";
}
byId("empty").addEventListener("click", () => {
  size.value = size.value === "0" ? "10" : "0";
  replay();
});
size.addEventListener("input", replay);
historyOn.addEventListener("change", replay);
replay();

const lessons = {
  empty:
    "Nothing was retrieved. No grader should give credit. A positive score here warrants checking the cache.",
  "empty-stale":
    "The full prompt contains “30 days” from an earlier message. The search returned nothing. Score retrieved passages separately.",
  decoy:
    "The right words appear in a draft. Checking the source ID catches the mistake.",
  "decoy-stale":
    "Yesterday’s chat and an unapproved draft both say 30 days. Neither is the approved source.",
  "outdated-stale":
    "The old chat agrees with an outdated policy. Even matching the document ID misses the revision change.",
  outdated:
    "The document ID is correct, but search returned revision 1. Checking against the catalog reveals the stale copy.",
  correct:
    "The current policy supports the answer. This positive check catches a grader that always gives zero.",
  "correct-stale":
    "Both the chat and the current policy contain “30 days”. The fetched policy is sufficient evidence on its own.",
};
function chooseCase() {
  const key = byId("scenario").value;
  const { hit, scores, expected } = trials.cases[key];
  byId("source").textContent = hit
    ? hit[0] + " · revision " + hit[1]
    : "No documents returned";
  byId("lesson").textContent = lessons[key];
  const rows = [
    "Full prompt",
    "Retrieved text",
    "Text + source ID",
    "Text + ID + revision",
  ];
  byId("rules").replaceChildren(
    ...rows.map((name, i) => {
      const row = document.createElement("div");
      const label = document.createElement("dt");
      const result = document.createElement("dd");
      label.textContent = name;
      const valid = scores[i] === expected;
      result.textContent = valid
        ? scores[i]
          ? "Yes · earned"
          : "No · correct"
        : scores[i]
          ? "Yes · false pass"
          : "No · missed";
      result.classList.toggle("bad", !valid);
      row.append(label, result);
      return row;
    }),
  );
}
byId("scenario").addEventListener("change", chooseCase);
chooseCase();

function countTrials() {
  const metric = byId("metric").value;
  const rows = trials.retry.planned.map((key) => [
    key,
    trials.retry.results[key],
  ]);
  let count = 0;
  byId("matrix").replaceChildren(
    ...rows.map(([key, row]) => {
      const included =
        metric === "first"
          ? row[0]
          : metric === "any"
            ? row.some(Boolean)
            : row.every(Boolean);
      if (included) count++;
      const tr = document.createElement("tr");
      const task = document.createElement("th");
      task.textContent = key;
      task.scope = "row";
      tr.append(task);
      row.forEach((v, i) => {
        const td = document.createElement("td");
        td.textContent = v ? "Pass" : "Fail";
        td.className = v ? "ok" : "miss";
        if (metric === "first" && i === 0) td.classList.add("selected");
        tr.append(td);
      });
      const answer = document.createElement("td");
      answer.textContent = included ? "Yes" : "No";
      answer.className = included ? "ok" : "miss";
      tr.append(answer);
      return tr;
    }),
  );
  byId("summary").textContent = trials.summary;
  byId("rate").textContent = count + "/" + rows.length;
  byId("implication").textContent = {
    any: "The judge got every task right at least once. It got two right on the first try.",
    first:
      "On two tasks the judge disagreed with the reviewer the first time. Who would catch those errors?",
    every:
      "Only the receipt decisions matched every time. Review the other three before expanding the pilot.",
  }[metric];
}
byId("metric").addEventListener("change", countTrials);
countTrials();
function loop() {
  const stop = byId("guard").checked;
  const [calls, units] = trials.loop[stop ? "repeat_limit" : "attempt_limit"];
  byId("calls").textContent = calls + " calls · " + units + " units";
  byId("steps").replaceChildren(
    ...Array.from({ length: 5 }, (_, i) => {
      const block = document.createElement("span");
      block.textContent = i < calls ? String(i + 1) : "–";
      if (i < calls) block.className = "used";
      return block;
    }),
  );
  byId("stop").textContent = stop
    ? "The second identical result triggered a stop. Hand off the pending refund for review."
    : "The five-call limit ended the run. The refund is still unverified.";
}
byId("guard").addEventListener("change", loop);
loop();

const ruleNames = {
  first: "First vote",
  agree2: "Review splits",
  majority3: "Majority of 3",
  tiebreak: "Tiebreak",
};
const symbols = { correct: "✓", wrong: "×", review: "?" };
function marker(outcome) {
  const b = document.createElement("b");
  b.className = outcome === "correct" ? "good" : outcome;
  b.textContent = symbols[outcome];
  b.setAttribute("aria-hidden", "true");
  return b;
}
function decisions() {
  const key = byId("history-choice").value;
  const { trials: votes, rules } = trials.policies[key];
  const tasks = Object.keys(votes);
  const mistake = Number(byId("mistake").value);
  byId("mistake-units").textContent =
    mistake + (mistake === 1 ? " unit" : " units");
  const amount = (r) => r.requested_slots + 10 * r.review + mistake * r.wrong;
  byId("vote-log").replaceChildren(
    ...tasks.map((task) => {
      const row = document.createElement("span");
      row.append(task);
      const marks = document.createElement("span");
      const labels = votes[task].map((v) => (v ? "correct" : "wrong"));
      marks.setAttribute("role", "img");
      marks.setAttribute("aria-label", labels.join(", "));
      marks.append(...labels.map(marker));
      row.append(marks);
      return row;
    }),
  );
  byId("decision-rows").replaceChildren(
    ...Object.entries(ruleNames).map(([id, name]) => {
      const entry = rules[id];
      const row = document.createElement("tr");
      const heading = document.createElement("th");
      heading.scope = "row";
      heading.textContent = name;
      const marks = document.createElement("td");
      const cells = document.createElement("span");
      cells.setAttribute("role", "img");
      const title = entry.rows
        .map(({ row, outcome }) => tasks[row - 1] + " " + outcome)
        .join(", ");
      cells.setAttribute("aria-label", title);
      cells.title = title;
      cells.append(...entry.rows.map(({ outcome }) => marker(outcome)));
      marks.append(cells);
      const calls = document.createElement("td");
      calls.textContent = entry.requested_slots;
      const cost = document.createElement("td");
      cost.textContent = amount(entry);
      row.append(heading, marks, calls, cost);
      return row;
    }),
  );
  const r = rules.agree2;
  const delta = amount(rules.majority3) - amount(r);
  const comparison =
    delta === 0
      ? "Both rules cost the same."
      : "The three-vote rule costs " +
        Math.abs(delta) +
        (Math.abs(delta) === 1 ? " unit " : " units ") +
        (delta > 0 ? "more." : "less.");
  byId("decision-note").textContent =
    "Reviewing split votes sends " +
    r.review +
    " of 4 cases to a person. " +
    "Wrong automatic decisions drop from " +
    rules.majority3.wrong +
    " to " +
    r.wrong +
    ". " +
    comparison;
  if (r.wrong === rules.majority3.wrong) {
    byId("decision-note").textContent =
      "No votes split. Both rules make " +
      r.wrong +
      " wrong automatic decisions. " +
      comparison;
  }
}
byId("history-choice").addEventListener("change", decisions);
byId("mistake").addEventListener("input", decisions);
decisions();

function followUp() {
  const days = Number(byId("days").value);
  const row = trials.outcomes[days - 1];
  byId("days-label").textContent = days + (days === 1 ? " day" : " days");
  for (const [id, value] of [["reported", row.reported], ["verified", row.resolved]]) {
    byId(id).textContent = value + "/" + row.total + " · " + Math.round(100 * value / row.total) + "%";
    const blocks = Array.from({length: row.total}, (_, n) => {
      const item = document.createElement("span");
      if (n < value) item.className = "filled";
      return item;
    });
    byId(id + "-bar").replaceChildren(...blocks);
  }
  for (const label of ["reopened", "refunded", "unresolved", "unknown"]) {
    byId("out-" + label).textContent = row[label];
  }
  byId("out-caption").textContent = row.unknown === 1
    ? "One record is missing. It stays in the total. A short window can miss later reversals."
    : "One record is missing. One ticket has only two days of follow-up. Both stay in the total.";
}
byId("days").addEventListener("input", followUp);
followUp();
