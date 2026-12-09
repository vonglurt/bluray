// Add to Disc: drop videos on the icon (from SharedVM, any folder, or aliases from the preview).
// Each moves with its same-name .txt into the disc folder you pick, if it fits on the disc.
const TITLE = "Add to Disc";

function main(dropped) {
  working("Looking for disc folders…");
  const list = toolJSON("folders");
  if (!dropped)
    dropped = app.chooseFile({withPrompt: "Choose videos to put on a disc (their .txt files come along):",
                              multipleSelectionsAllowed: true, defaultLocation: Path(list.queue)})
                 .map(p => p.toString());
  const items = [`New disc folder: ${list.next_folder}`]
    .concat(list.folders.map(f => `${f.name}   (${f.fill_pct}% full)`));
  const chosen = pick(items, `Put the ${dropped.length} dropped item(s), with their matching files, into:`, "Add");
  const args = ["add"].concat(dropped);
  const i = items.indexOf(chosen);
  if (i > 0) args.push("--to", list.folders[i - 1].folder);
  working("Measuring and moving…");
  const r = toolJSON(...args);
  if (ask(r.text, ["OK", "Show in Finder"]) === "Show in Finder") sh("open " + q(r.folder));
}
