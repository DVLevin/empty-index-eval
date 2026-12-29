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
  const [whole, evidence] = trials.scores[historyOn.checked ? "stale" : "fresh"][n];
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
  decoy: "The right words appear in a draft. Checking the source ID catches the mistake.",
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
  byId("source").textContent = hit ? hit[0] + " · revision " + hit[1] : "No documents returned";
  byId("lesson").textContent = lessons[key];
  const rows = ["Full prompt", "Retrieved text", "Text + source ID", "Text + ID + revision"];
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
