// Undo Disc Folder: drop a disc folder that hasn't been burned. Its files go back to SharedVM and
// the empty folder is removed. Refuses folders in Burned.
const TITLE = "Undo Disc Folder";

function main(dropped) {
  const folder = dropped ? oneFolder(dropped, "one disc folder (SharedVM-…) that hasn't been burned")
                         : pickDiscFolder("Move which disc folder's files back to the queue?");
  ask("Move every file in " + nameOf(folder) + " back to the download queue and remove the folder?",
      ["Cancel", "Move Back"]);
  working("Moving files back…");
  tell(tool("unstage", folder));
}
