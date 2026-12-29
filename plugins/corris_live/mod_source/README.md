# MWE Live View (game mod of the Corris Live plugin)

Source of `../mod/MWELiveView.dll`, an MSCLoader mod for My Winter Car. The Corris Live plugin
copies that one file into the MSCLoader Mods folder you choose (Tools > Corris Live > Install
Live View Mod...) and removes it again on request.

What it does, and only this:
- reads the car's state: every value the game would save (the PlayMaker `Save*` actions'
  variables, the same keys as carparts.txt) and the variables of the Corris simulation FSMs
  (starter, electrics, fuel, mixture, combustion, oil, cooling, timing) plus PlayMaker globals;
- sends it to a program on **this PC only** (TCP 127.0.0.1:47811), one JSON object per line:
  `full` once a second, `live` five times a second; nothing is collected while nobody is
  connected, and anything a client sends is ignored;
- never changes the game or the save.

`MweLive.cs` also builds without MSCLoader (`-define:INJECT`, entry `MweLive.Loader.Init`) for
local tests; the released mod is `MweLiveMod.cs` + `MweLive.cs`.

Build: `build.bat "path\to\My Winter Car"` (MSCLoader installed there). Contains AI-assisted
code (stated in the mod's description and AssemblyTrademark, as MSCLoader asks).
