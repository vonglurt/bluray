// 1 Preview Discs: shows how the queue splits into discs, as a Finder folder of aliases. Moves nothing.
// Double-click: preview ~/Downloads/SharedVM.  Drop a folder on the icon: preview that folder instead.
const TITLE = "Preview Discs";

function main(dropped) {
  const args = ["preview"];
  if (dropped) args.push("--queue", oneFolder(dropped, "the folder to split, for example SharedVM"));
  working("Measuring discs…");
  const r = toolJSON(...args);
  sh("open " + q(r.preview));
  tell(r.text + "\n\nThe preview holds aliases only. Select one and press Space to play it." +
       "\n\nTo make these disc folders for real, open “2 Make Disc Folders”.");
}
