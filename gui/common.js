// Shared by every Blu-ray app. build-apps.sh puts this in front of each app's own script.
// The apps only ask questions and show results; bluray.py does all the checking and moving.
const app = Application.currentApplication();
app.includeStandardAdditions = true;
const PY = "/usr/bin/python3";
const TOOL = "@TOOL@";                       // filled in by build-apps.sh

function q(s) { return "'" + String(s).replace(/'/g, "'\\''") + "'"; }
function sh(cmd) { return app.doShellScript(cmd, {alteringLineEndings: false}).replace(/\s+$/, ""); }
function runTool(args) { return sh([PY, TOOL].concat(args).map(q).join(" ")); }
function tool(...args) { return runTool(args); }
function toolJSON(...args) { return JSON.parse(tool(...args, "--json")); }
function isFolder(p) { return sh("[ -d " + q(p) + " ] && echo yes || echo no") === "yes"; }
function nameOf(p) { return String(p).replace(/\/+$/, "").split("/").pop(); }
function cancelled() { const e = new Error("User canceled."); e.errorNumber = -128; return e; }

function ask(text, buttons, opts) {
  opts = opts || {};
  const o = {withTitle: TITLE, buttons: buttons, defaultButton: opts.def || buttons[buttons.length - 1],
             withIcon: opts.icon || "note"};
  if (buttons.indexOf("Cancel") >= 0) o.cancelButton = "Cancel";
  app.activate();
  return app.displayDialog(text, o).buttonReturned;
}

function tell(text, icon) { ask(text, ["OK"], {icon: icon}); }

function pick(items, prompt, okName, def) {
  app.activate();
  const r = app.chooseFromList(items, {withTitle: TITLE, withPrompt: prompt, defaultItems: [def || items[0]],
                                       okButtonName: okName || "OK", cancelButtonName: "Cancel"});
  if (r === false) throw cancelled();
  return r[0];
}

function working(text) {                     // the applet's progress window, while bluray.py runs
  try { Progress.totalUnitCount = -1; Progress.description = text; } catch (e) {}
}

function oneFolder(dropped, what) {
  const folders = dropped.filter(isFolder);
  if (folders.length !== 1) throw new Error("Drop just one folder on this app: " + what + ".");
  return folders[0];
}

function pickDiscFolder(prompt) {            // double-click: choose among the disc folders not yet burned
  working("Looking for disc folders…");
  const list = toolJSON("folders");
  if (!list.folders.length) {
    tell("No disc folders are waiting to be burned in " + list.dest + ".\n\nMake some with “2 Make Disc Folders” first.");
    throw cancelled();
  }
  const items = list.folders.map(f => `${f.name}   (${f.fill_pct}% of a disc, ${f.files} files)`);
  return list.folders[items.indexOf(pick(items, prompt, "Next"))].folder;
}

function guarded(fn, arg) {
  try { fn(arg); }
  catch (e) {
    if (e.errorNumber === -128) return;      // Cancel
    tell(String(e.message || e), "stop");
  }
}

function run() { guarded(main); }                                        // double-click
function openDocuments(docs) { guarded(main, docs.map(d => d.toString())); }  // drag and drop
