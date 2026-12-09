// 2 Make Disc Folders: moves the queue, alphabetically and with each video's .txt, into
// ~/Downloads/SharedVM-YYYY-MM-DD[-PartN] folders, one per disc. Does not burn.
// Double-click: use ~/Downloads/SharedVM.  Drop a folder on the icon: split that folder instead.
const TITLE = "Make Disc Folders";

function main(dropped) {
  const extra = dropped ? ["--queue", oneFolder(dropped, "the folder to split, for example SharedVM")] : [];
  working("Measuring discs…");
  const plan = toolJSON("plan", ...extra);
  if (!plan.parts.length) { tell(plan.text); return; }
  const full = plan.full_parts, partial = plan.parts.length - full;
  const s = full > 1 ? "s" : "";
  let buttons;
  if (full && partial) buttons = ["Cancel", "Include Partial Disc", `Make ${full} Full Disc${s}`];
  else if (full) buttons = ["Cancel", `Make ${full} Disc Folder${s}`];
  else buttons = ["Cancel", "Make Partial Disc Folder"];
  const b = ask(plan.text + "\n\nMove these files into disc folders now? (“Undo Disc Folder” puts them back.)", buttons);
  const args = ["stage", ...extra];
  if (b.indexOf("Partial") >= 0) args.push("--include-partial");
  working("Moving files…");
  const r = toolJSON(...args);
  if (ask(r.text + "\n\nNext: drop a folder on “3 Burn Disc”.", ["OK", "Show in Finder"]) === "Show in Finder")
    sh("open -R " + r.folders.map(q).join(" "));
}
