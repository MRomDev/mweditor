# Changelog

All notable changes to My Winter Editor. The build number is shown in the window title,
in About and in the exe's file properties.

## Not released yet

### Changed
- Releases are built by GitHub Actions from the tagged source code, with the same tool
  versions every time (`requirements-build.txt`). The README says which connections the
  editor makes (only the update check, which can be turned off).

## 1.1.1 (2027-01-02)

Changes since **1.1**.

### Added
- *? > Nexus Mods Page* opens the editor's page on Nexus Mods.

### Fixed
- Search: typing in the search field showed an error ("KeyError") for almost every letter and
  left the list incomplete; it came from the groups of part variants added in 1.1
  (GitHub issue #1).

## 1.1 (2027-01-02)

Changes since **1.0.1**.

### Added
- **Part Preview** (Tools > Part Preview): the selected car part in 3D in a side panel next
  to its values, as the save has it: paint colour and finish (rusty, new, metallic, matte,
  polished rims...), rust on rusty parts (patches where the game puts them, over the paint colour), and the tyre on a wheel (tread and size). Turn it
  with the mouse, zoom with the wheel. Built into the editor: no plugin, no pictures to
  generate first; the models come from the game cache (below), all 231 parts the shops sell.
  Needs OpenGL 3.3 (the panel says so when the graphics driver lacks it). The part turns
  every way, over the top and underneath.
- **Options > 3D**: *Enable 3D Views* (off: no OpenGL at all, Part Preview is not offered and
  the Corris model is not read from the game) and *Frame Rate Limit* (30 or 60 FPS, 60 by
  default; the 3D views also draw only when something changes).
- Info column: wheels show their tyre ("Studded (Nuijapoika)", "No tyre") and its size
  ("175/75 R14"), and the rim finish (rusty, painted, polished, matte); the keys are named
  Tyre Type, Tyre Size and Paint Colour.
- **Car Diagnostics** (Tools > Car Diagnostics, replaces Issue Report): says whether the
  Corris will start and why not, using the game's own start rules (battery and wiring,
  starter, fuel and carburettor, ignition, cylinders, timing marks, cold weather), grouped by
  system. Simple causes have an *Apply Fix* button (tighten loose wire bolts, top up fuel,
  set the carburettor chamber or timing marks) with *Undo Fix*; nothing is written until you
  save. Impossible values in the open files are still listed here.
  A **Bolts** group lists every installed part whose bolts are not fully tight, with the
  wrench for each bolt (e.g. *Starter: bolt 2 (8 mm, 3 of 8)*; parts with no tight bolt can
  fall off) and *Tighten all its bolts*; loose wire bolts name their wrench too. The sizes
  of all 590 bolts of the Corris parts come from the game's own data.
- **Corris Live** plugin (0.4 Alpha): Car Diagnostics on the running game, refreshed several
  times a second. **Start Helper** says the next step while you start the car (key, fuel
  pump, priming, choke, keep cranking or stop) and sees the starter turn; **Fixing Guide**
  lists what keeps the car from starting, with a "?" for what to do in the game, and ticks
  each point off as you fix it. Needs MSCLoader for My Winter Car and the small read-only
  MWE Live View mod, which Tools > Corris Live > Install Live View Mod... copies into your
  Mods folder (its source ships with the plugin).
- Plugins can use the diagnostics (`api.diagnose`, `api.will_start`, `api.diagnostics`) and
  add their own car-state source to the window (`api.register_diagnostics_source`), e.g. a
  live state from the running game, with their own buttons in the window (a button can be
  shown only while it applies).
- **Game cache** (Options > Game Cache...): MWE reads what its 3D views and bolt positions
  need from your own copy of My Winter Car by itself, with its own reader of the game files
  (no UnityPy, numpy or PIL; about 1.5 s for the Corris model, 8x faster than before). It is
  read once in the background and again only after a game update; the window shows what is
  cached and can rebuild or delete it. Nothing of the game is shipped or shared.
  Plugins share it (`api.game_cache`, `api.game_cache_ensure`) instead of each reading the
  game on its own. Test builds compare every object the reader reads with UnityPy and log
  any difference (`crosscheck.log` in the cache folder). The window shows how much disk each
  part of the cache takes.

### Changed
- The list groups parts: a kind with its count (*14" Wheel (SLX) [8]*, *Alternator [8]*) opens
  into its instances (*14" Wheel (SLX) 01*, ...); click an instance for its values as before.
  Variants the game counts together (*Bootlid (Standard)*, *Bootlid (GT)*, *Grille (SLX)*,
  bucket seats...) get a group of their own too.
  The search shows matching instances under their kind, opened. Items keep their values
  together: *Juice Concentrate 10* shows its position and what it contains (juice, kilju,
  sweetness, yeast...) in one table.
- The main window opens at 1320 x 660 the first time (smaller on small screens) and remembers its size,
  position, the split between the list and the entries (now a handle you can drag) and the
  side panels. The Key column no longer takes the width from Value and Info (long keys are
  shortened, the whole key is in the tooltip).
- Info column: the paint type of body parts now follows the game's own list (0 Rusty,
  1 Overspray, 2 New paint, 3 Metallic, 4 Matte, ...); it used to show wrong names.
- **Corris VIN Viewer** plugin 1.1: drawn by the editor's own 3D engine from the game cache,
  so it needs no libraries of its own (the plugin is a few files instead of ~500 MB) and opens
  in under a second. Besides the car as its VIN describes it, it shows the car **as the save
  has it**: missing parts as red outlines, loose bolts and unconnected wires in colour, and the
  Car Diagnostics findings of the open save listed next to the VIN plate and marked in 3D. It
  follows the save as you edit it. Turns every way like Part Preview.
- Downloads: the editor and each plugin are separate zips (*MWEditor-1.1.zip*,
  *MWE-Plugin-Corris-VIN-Viewer-1.1.zip*, ...); unzip the plugins you want into the editor's
  folder.
- **License: GPL-3.0** instead of CC BY-NC 4.0 (the editor is built on PyQt5, which is
  GPL-3.0). The license text now ships with the program as `LICENSE.txt`. Releases up to
  1.0.1 stay under CC BY-NC 4.0.

## 1.0.1 (2026-12-27)

Changes since **1.0**.

### Added
- **Info column** in the entries table: what a value means, next to the number.
  - Colours show a colour square, positions a **Map** button that opens a small map
    with the point (installed parts say "On the car").
  - Car parts: installed or not, bolts tight ("5 of 6 bolts tight"), wear with a grade,
    paint type, fluid levels with the game's capacities ("31 of 54 L"), fan belt, carb
    setting, wheel alignment, odometer.
  - Single save values: the ad phone numbers (taxi and advert mailer jobs, Reijo's Corris,
    garage rent), day of the week, hour, taxi and advert jobs, wipers, moped fuel tap,
    jacket and coverall, CDs, keys, money, fuel prices, player needs and more.
  - The meanings come from the game's own logic; lists and dictionaries show their first
    values.
- The ad phone numbers in the list have names ("Garage Rent (phone 08-642891)") instead of
  bare numbers.

### Changed
- The editor now comes as a **folder** (`mweditor.exe` + `_internal`) in a zip instead of one
  exe. A one-file exe unpacks itself to a temp folder on every start, which some antivirus
  programs flag by mistake; the folder also starts faster. Keep `mweditor.exe` next to
  `_internal`.
- The plugins are unchanged: the 1.0 Alpha plugin zips work with 1.0.1.

### Fixed
- **Corris VIN Viewer** did not open in the released editor: choosing *Tools > Corris >
  VIN Viewer (3D)* closed the whole editor (a standard Python module the 3D view needs was
  missing from the exe). It now opens, with the same 1.0 Alpha plugin.
- *VIN Viewer (3D)* is available only when a save with the Corris VIN (carparts.txt) is
  open; until then it is greyed out and its tooltip says why.
- An unexpected error in a menu, button or plugin no longer closes the editor: it shows a
  message with the details and the editor keeps running.

## 1.0 (2026-12-26)

Changes since **1.0 Alpha**.

### Added
- **Save backups**: before saving, the save files are copied to an `MWE Backups` folder
  next to them (one folder per save, the last 20 are kept). *Options > Make Backup*,
  *Options > Open Backups Folder*.
- **Safe saving**: the file is written to a temporary file, read back and checked, and only
  then replaces the save. A failed save leaves the old file untouched.
- **Check before saving**: warns about values the game would not expect (NaN, wear outside
  0-100, negative bolt tightness, zero scale...) with *Save anyway / Cancel*.
  *Options > Check issues when saving*. The same check on demand: *Tools > Issue Report*.
- **Euler angles**: rotations in *Edit Transform* as X/Y/Z degrees instead of a quaternion
  (*Options > Use Euler Angles*). Untouched angles keep the exact original value.
- **Display Raw Names**: show save keys (`VIN1331`) instead of part names everywhere.
- **Update check**: looks for a newer release on GitHub at start-up
  (*Options > Check For Updates*) or on demand (*? > Check for Updates...*).
- **Game folder**: *Options > Game Folder...* (found in Steam automatically until set).
  *File > Launch game*, *File > Launch game (steam)* and *File > Open in explorer* now work.
- **Parameter names** next to the save keys in the entries table
  (`VIN2041DAT - Fuel Level`).
- **Parts Review** dialog: parts grouped by type with wear bars, search, teleport and map
  actions, and a **Report Generator** for wear reports.
- **Item Cleaner** (was World Cleaner): condition builder with AND/OR groups, more fields,
  distance filter from a point picked on the map.
- **Manage Keys** dialog, **Time** dialog, **Dark theme**.
- **Compare to Save**: compare with any save file, results open in the browser.
- **Plugins**: a *Plugins* menu; plugins live in the `plugins` folder next to the exe and
  can be switched on and off. Plugins that need the game files stay disabled until the game
  folder is known. Included:
  - **HD Map**: the full in-game map capture (8 px/m), loads as you zoom.
  - **Corris VIN Viewer**: the Corris built to the VIN of the open save, in 3D, with the
    museum inspection checklist (the model is extracted from your own game files).
- **New map**: higher quality map picture with exact game coordinates. Zooming out stops
  when the whole map is in the window, zooming in stops at 48 px/m; the area around the
  map is dark instead of white.
- *? > Report a Bug...* opens the GitHub issue page; the About feedback button does too.
- App **icon**, version and **build number** in the window title, About and file properties.

### Changed
- **Part names updated to the current game**: 287 parts, 80 items and the part parameters,
  taken from the game data and reviewed by hand (new parts, shop and catalogue names,
  variants). All windows use the same names; names you add in `mwe.ini` (section
  *Localization*) now extend the built-in names instead of replacing all of them.
- Teleport and the Item Cleaner map show part names instead of save keys.
- Errors are shown instead of being ignored (opening a file, editing a value, part orders).
- About: "by MRomDev, UI based on MSCEditor by durkhaz".

### Fixed
- *Options > Make Backup* did nothing: saving overwrote the save without a copy.
- The other *Options* items (updates, Euler angles, raw names, check issues) did nothing.
- A damaged or cut-off save file opened silently with only part of its values; saving it
  would have lost the rest. Such files are now refused with an explanation.
- Wrong part names: rear lights left/right were swapped, the carburettor was shown as
  "1bcarb", power brake parts were mixed up; the "(b)" marks are gone.
- Disabled menu items that were never implemented now work (see *Added*).
- File dialogs did not show hidden folders, so the save folder in AppData could not be
  reached. They now show hidden folders and open in the save folder.
- **Rivett Report** limits are now taken from the game's own engine logic:
  - valve clearances target 5.00, with the tolerance of the installed camshaft
    (stock ±2.00, racing A-D ±1.75/1.25/1.00/0.75); the exhaust/intake labels were swapped;
  - spark timing: best 15.0, retarded below 5, advanced above 15;
  - cam timing shows crank - cam (0 = good, +5 spits, -5 backfires);
  - fan belt: 1.0 is ideal, above 6 the belt is off;
  - wheel alignment: each front wheel within ±0.1, as in the inspection;
  - fluid capacities from the game (oil 3.7, coolant 8.5, gearbox 6.3...), oil
    contamination on its real 0-100 scale;
  - parts that are not installed show "No part" instead of a wrong "Bad";
  - the hints explain what each setting does and what Fleetari sets.

## 1.0 Alpha (2026-02-01)

First public version.
