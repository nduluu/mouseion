// Make a new version of a text after correcting it.
//
//   1. Put the corrected book files in place (data/works/<work>/texts/<folder>/NN.json).
//   2. node tools/new_version.js <work> <folder> "What changed"
//      e.g. node tools/new_version.js iliad ita-monti "Corrected 12 misprints in books 3 and 5."
//   3. Commit everything (the new files, the v<n> folder and work.json).
//
// The tool copies the last committed files into texts/<folder>/v<n>/ (n = the
// version being replaced), so links to that version keep showing exactly
// what they showed, and adds version n+1 with today's date and your note to
// the text's record in work.json. Only the books that changed are noted.
//
// If you already committed the corrected files, name the commit that still
// has the old ones:  --from HEAD~1
const fs = require("fs");
const path = require("path");
const { execFileSync } = require("child_process");

const ROOT = path.join(__dirname, "..");
const args = process.argv.slice(2);
let from = "HEAD";
const fi = args.indexOf("--from");
if (fi >= 0) { from = args[fi + 1]; args.splice(fi, 2); }
const [workId, folder, note] = args;
if (!workId || !folder || !note) {
  console.error('Usage: node tools/new_version.js <work> <folder> "What changed" [--from <commit>]');
  process.exit(1);
}

const workFile = path.join(ROOT, "data", "works", workId, "work.json");
const work = JSON.parse(fs.readFileSync(workFile, "utf8"));
const entry = [...work.nodes, ...work.translations].find((e) => e.text && e.text.path && e.text.path.split("/").pop() === folder);
if (!entry) { console.error("No text with the folder " + folder + " in " + workId); process.exit(1); }

const dir = path.join(ROOT, "data", "works", workId, entry.text.path);
const rel = path.relative(ROOT, dir).split(path.sep).join("/");
const versions = entry.text.versions || (entry.text.versions = [{ v: 1, date: "unknown", note: "First published on Mouseion." }]);
const current = versions[versions.length - 1].v;
const archive = path.join(dir, "v" + current);
if (fs.existsSync(archive)) { console.error("The folder " + path.relative(ROOT, archive) + " already exists."); process.exit(1); }

const old = (file) => {
  try { return execFileSync("git", ["show", from + ":" + rel + "/" + file], { cwd: ROOT, maxBuffer: 1 << 28 }).toString(); }
  catch (e) { return null; }
};

const files = fs.readdirSync(dir).filter((f) => /^\d+\.json$/.test(f)).sort();
const changed = [];
const saved = [];
for (const f of files) {
  const before = old(f);
  if (before == null) continue; // a new book: nothing to keep
  saved.push([f, before]);
  if (before !== fs.readFileSync(path.join(dir, f), "utf8")) changed.push(Number(f.slice(0, -5)));
}
if (!changed.length) {
  console.error("No book differs from " + from + ". Put the corrected files in place first," +
    " or, if you already committed them, add --from HEAD~1.");
  process.exit(1);
}

fs.mkdirSync(archive);
for (const [f, text] of saved) fs.writeFileSync(path.join(archive, f), text);
const next = { v: current + 1, date: new Date().toISOString().slice(0, 10), note, books: changed };
versions.push(next);
fs.writeFileSync(workFile, JSON.stringify(work, null, 2) + "\n");

console.log("Version " + current + " kept in " + path.relative(ROOT, archive) + " (" + saved.length + " books).");
console.log("Version " + next.v + " added (" + next.date + "): books " + changed.join(", ") + " changed.");
console.log("Now commit: git add -A && git commit -m \"" + workId + "/" + folder + ": version " + next.v + "\"");
