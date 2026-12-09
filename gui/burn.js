// 3 Burn Disc: drop a disc folder on the icon (or double-click and pick one). It checks the drive and
// the fit, asks, then burns in a Terminal window at 4x with verify. A verified disc ejects and its
// folder moves to ~/Downloads/Burned.
const TITLE = "Burn Disc";

function main(dropped) {
  const folder = dropped ? oneFolder(dropped, "one disc folder (SharedVM-…)")
                         : pickDiscFolder("Which disc folder do you want to burn?");
  working("Checking the drive and the disc…");
  const c = toolJSON("burn", folder, "--dry-run");
  if (c.problems.length) {
    tell("Can't burn " + c.name + " yet:\n\n• " + c.problems.join("\n• ") +
         "\n\nFix that, then drop the folder on this app again.", "stop");
    return;
  }
  if (c.already_burned) ask(c.name + " is already in Burned. Burn another copy of it?", ["Cancel", "Burn Another Copy"]);
  let speed = "4";
  for (;;) {
    const pct = (100 * c.need_blocks / c.free_blocks).toFixed(1);
    const minutes = Math.round(2 * c.need_blocks * 2048 / (4.5e6 * Number(speed)) / 60);  // write + verify
    const b = ask(`Burn ${c.name} at ${speed}x?\n\n${c.files} files, ${pct}% of the blank ${c.media}.\n\n` +
                  `It runs in a Terminal window: write, verify, eject. About ${minutes} minutes. ` +
                  "Don't use the drive until the “burned, verified” notification." +
                  (c.already_burned ? "" : "\n\nWhen the disc verifies, the folder moves to Burned."),
                  ["Cancel", "Other Speed…", `Burn at ${speed}x`]);
    if (b !== "Other Speed…") break;
    const speeds = (c.speeds || "2x, 4x, 6x").split(/,\s*/);
    speed = pick(speeds, "Burn speed (4x is the default):", "OK", speed + "x").replace(/x$/i, "");
  }
  tool("burn", folder, "--speed", speed, "--terminal");
  tell("Burning " + c.name + " at " + speed + "x in a Terminal window.\n\n" +
       "Leave the disc in and the Mac on until the notification says it is burned and verified.");
}
