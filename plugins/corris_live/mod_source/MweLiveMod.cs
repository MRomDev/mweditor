// MSCLoader entry of MWE Live View: starts the Snapshot component once the game is loaded.
// See MweLive.cs for what it sends (127.0.0.1 only, read-only).

using System.Reflection;
using MSCLoader;

// MSCLoader asks mods to disclose AI-generated code here and in the description
[assembly: AssemblyTitle("MWE Live View")]
[assembly: AssemblyTrademark("Contains AI-assisted code")]
[assembly: AssemblyVersion("0.4.0.0")]

namespace MweLive
{
    public class MweLiveViewMod : Mod
    {
        public override string ID { get { return "MWELiveView"; } }
        public override string Name { get { return "MWE Live View"; } }
        public override string Version { get { return Snapshot.Version; } }
        public override string Author { get { return "MRomDev"; } }
        public override string Description
        {
            get
            {
                return "Live state of the Corris for My Winter Editor (Tools > Car Diagnostics, Corris Live"
                     + " plugin): will it start right now, and why not. Read-only; talks only to programs on"
                     + " this PC (127.0.0.1:" + Snapshot.Port + "). Contains AI-assisted code.";
            }
        }
        public override Game SupportedGames { get { return Game.MyWinterCar; } }

        public override void ModSetup()
        {
            SetupFunction(Setup.OnLoad, OnLoad);
        }

        void OnLoad()
        {
            Snapshot.Start();
        }
    }
}
