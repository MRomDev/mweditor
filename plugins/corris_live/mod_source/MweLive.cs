// MWE Live - snapshot of the Corris from the running My Winter Car, for the editor's
// Car Diagnostics window (the "Corris Live" plugin reads it).
//
// How: a TCP server on 127.0.0.1:47811 (this PC only). A client (the editor plugin) gets one
// JSON object per line, newest state only (a slow client skips states, never lags behind):
//   {"type":"full", ...}  every second: "files" = every value the game saves (ES2 Save*
//             actions in PlayMaker FSMs: uniqueTag + saveValue) with the value it has RIGHT
//             NOW, grouped by save file (carparts.txt keys), plus "live"
//   {"type":"live", ...}  5 times a second: "live" only = variables and active states of the
//             Corris simulation FSMs (starter, electrics, fuel, mixture, combustion, ...)
// Nothing is collected while no client is connected. Input from clients is ignored.
//
// Loader-independent core: Snapshot is a plain MonoBehaviour, started by the MSCLoader mod
// (MweLiveMod.cs) or, in local tests, by the injector (Loader.Init, built with INJECT).
// Read-only: it never changes the game.
//
// Compiled for the game's Mono 2.0 profile (C# 3), see build.bat.

using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Reflection;
using System.Threading;
using System.Text;
using UnityEngine;
using HutongGames.PlayMaker;

namespace MweLive
{
#if INJECT
    // local tests only (loaded by an injector); never in the released mod
    public static class Loader
    {
        static bool hooked;

        // entry for the injector: runs on a foreign thread, so only hook the main thread
        public static void Init()
        {
            if (hooked) return;
            hooked = true;
            Camera.onPreRender += OnPreRender;
        }

        static void OnPreRender(Camera cam)
        {
            Camera.onPreRender -= OnPreRender;
            Snapshot.Start();
        }
    }
#endif

    public class Snapshot : MonoBehaviour
    {
        public const string Version = "0.4";
        public const int Port = 47811;
        const float FullEvery = 1f;
        const float LiveEvery = 0.2f;
        const float RescanEvery = 20f;

        static readonly string[][] LiveFsms = {
            new[] {"starter", "CORRIS/Simulation/STARTERxCorris", "Starter"},
            new[] {"electrics", "CORRIS/Simulation/Systems/Electrics", "Electrics"},
            new[] {"fuel", "CORRIS/Simulation/Engine/Fuel", "FuelLine"},
            new[] {"mixture", "CORRIS/Simulation/Engine/Fuel", "Mixture"},
            new[] {"combustion", "CORRIS/Simulation/Engine/Combustion", "Cylinders"},
            new[] {"oil", "CORRIS/Simulation/Engine/Oil", "Pressure"},
            new[] {"cooling", "CORRIS/Simulation/Systems/Cooling", "Cooling"},
            new[] {"timing", "CORRIS/Simulation/Systems/EngineTiming", "TimingData"},
        };

        class Binding
        {
            public string File;
            public FsmString Tag;
            public object Value;
        }

        // one connected client; its own thread sends the newest message of each type
        class Client
        {
            public TcpClient Tcp;
            public readonly object Lock = new object();
            public readonly AutoResetEvent Wake = new AutoResetEvent(false);
            public string Full, Live;
            public volatile bool Dead;

            public void Offer(string full, string live)
            {
                lock (Lock)
                {
                    if (full != null) Full = full;
                    if (live != null) Live = live;
                }
                Wake.Set();
            }

            public void Run()
            {
                try
                {
                    NetworkStream s = Tcp.GetStream();
                    UTF8Encoding utf8 = new UTF8Encoding(false);
                    while (!Dead)
                    {
                        Wake.WaitOne(1000, false);
                        string full, live;
                        lock (Lock) { full = Full; live = Live; Full = null; Live = null; }
                        if (full != null) { byte[] b = utf8.GetBytes(full + "\n"); s.Write(b, 0, b.Length); }
                        if (live != null) { byte[] b = utf8.GetBytes(live + "\n"); s.Write(b, 0, b.Length); }
                        if (Tcp.Client.Poll(0, SelectMode.SelectRead) && Tcp.Available == 0)
                            Dead = true;            // the client closed the connection
                        else if (Tcp.Available > 0)
                        {
                            byte[] junk = new byte[Tcp.Available];
                            s.Read(junk, 0, junk.Length);     // input is ignored
                        }
                    }
                }
                catch (Exception) { }
                Dead = true;
                try { Tcp.Close(); } catch (Exception) { }
            }
        }

        List<Binding> bindings = new List<Binding>();
        List<Client> clients = new List<Client>();
        TcpListener listener;
        float nextFull, nextLive, nextScan;
        string status = "";
        float statusUntil;

        public static void Start()
        {
            if (GameObject.Find("MweLive") != null) return;
            GameObject go = new GameObject("MweLive");
            DontDestroyOnLoad(go);
            go.AddComponent<Snapshot>();
        }

        void Awake()
        {
            try
            {
                listener = new TcpListener(IPAddress.Loopback, Port);
                listener.Start();
                Say("MWE Live " + Version + ": ready on 127.0.0.1:" + Port);
            }
            catch (Exception e)
            {
                listener = null;
                Say("MWE Live: port " + Port + " is busy (" + e.Message + ")");
            }
        }

        void Say(string s)
        {
            status = s;
            statusUntil = Time.realtimeSinceStartup + 6f;
        }

        void Update()
        {
            if (listener == null) return;
            try
            {
                while (listener.Pending())
                {
                    Client c = new Client();
                    c.Tcp = listener.AcceptTcpClient();
                    c.Tcp.NoDelay = true;
                    Thread th = new Thread(c.Run);
                    th.IsBackground = true;
                    th.Start();
                    clients.Add(c);
                    nextFull = 0f;          // a new client gets the full state at once
                    Say("MWE Live: editor connected");
                }
                clients.RemoveAll(delegate (Client c) { return c.Dead; });
                if (clients.Count == 0) return;     // nobody listens: collect nothing

                float now = Time.realtimeSinceStartup;
                string full = null, live = null;
                if (now >= nextFull)
                {
                    nextFull = now + FullEvery;
                    nextLive = now + LiveEvery;
                    if (now >= nextScan || bindings.Count == 0)
                    {
                        nextScan = now + RescanEvery;
                        Scan();
                    }
                    full = Message(true);
                }
                else if (now >= nextLive)
                {
                    nextLive = now + LiveEvery;
                    live = Message(false);
                }
                if (full != null || live != null)
                    foreach (Client c in clients) c.Offer(full, live);
            }
            catch (Exception e)
            {
                Say("MWE Live error: " + e.Message);
            }
        }

        void OnDestroy()
        {
            foreach (Client c in clients) { c.Dead = true; c.Wake.Set(); }
            if (listener != null) { try { listener.Stop(); } catch (Exception) { } }
        }

        void OnGUI()
        {
            if (Time.realtimeSinceStartup < statusUntil)
                GUI.Box(new Rect(10, Screen.height - 40, 720, 26), status);
        }

        // ------------------------------------------------------------ save bindings
        void Scan()
        {
            Dictionary<string, Binding> byTag = new Dictionary<string, Binding>();
            foreach (PlayMakerFSM fsm in FindObjectsOfType<PlayMakerFSM>())
            {
                // read only: FsmState.Actions LOADS the actions when they are not loaded yet,
                // and actions loaded outside the FSM's own start can lose the link to its
                // variables (wrong values saved). Touch only started FSMs and loaded states.
                FsmState[] states;
                try
                {
                    if (fsm.Fsm == null || !fsm.Fsm.Initialized) continue;
                    states = fsm.FsmStates;
                }
                catch { continue; }
                if (states == null) continue;
                foreach (FsmState st in states)
                {
                    FsmStateAction[] actions;
                    try
                    {
                        if (!st.ActionsLoaded) continue;
                        actions = st.Actions;
                    }
                    catch { continue; }
                    if (actions == null) continue;
                    foreach (FsmStateAction a in actions)
                        Bind(a, byTag);
                }
            }
            bindings = new List<Binding>(byTag.Values);
        }

        static void Bind(FsmStateAction a, Dictionary<string, Binding> byTag)
        {
            if (a == null) return;
            Type t = a.GetType();
            if (!t.Name.StartsWith("Save")) return;
            FieldInfo tagF = t.GetField("uniqueTag", BindingFlags.Public | BindingFlags.Instance);
            FieldInfo valF = t.GetField("saveValue", BindingFlags.Public | BindingFlags.Instance);
            if (tagF == null || valF == null) return;
            FsmString tag = tagF.GetValue(a) as FsmString;
            object val = valF.GetValue(a);
            if (tag == null || val == null || string.IsNullOrEmpty(tag.Value)) return;
            if (!(val is FsmFloat || val is FsmInt || val is FsmBool || val is FsmString)) return;
            string file = "";
            FieldInfo fileF = t.GetField("saveFile", BindingFlags.Public | BindingFlags.Instance);
            if (fileF != null)
            {
                FsmString fs = fileF.GetValue(a) as FsmString;
                if (fs != null && fs.Value != null) file = Path.GetFileName(fs.Value);
            }
            Binding b = new Binding();
            b.File = file;
            b.Tag = tag;
            b.Value = val;
            byTag[file + "|" + tag.Value] = b;
        }

        // ------------------------------------------------------------ JSON
        string Message(bool withFiles)
        {
            StringBuilder sb = new StringBuilder(withFiles ? 256 * 1024 : 4096);
            sb.Append("{\"type\":\"").Append(withFiles ? "full" : "live").Append("\",\"format\":2,\"mod\":\"")
              .Append(Version).Append("\",\"level\":");
            Str(sb, Application.loadedLevelName);
            if (withFiles) AppendFiles(sb);
            AppendLive(sb);
            sb.Append('}');
            return sb.ToString();
        }

        void AppendFiles(StringBuilder sb)
        {
            sb.Append(",\"files\":{");
            Dictionary<string, List<Binding>> perFile = new Dictionary<string, List<Binding>>();
            foreach (Binding b in bindings)
            {
                List<Binding> l;
                if (!perFile.TryGetValue(b.File, out l)) perFile[b.File] = l = new List<Binding>();
                l.Add(b);
            }
            bool firstFile = true;
            foreach (KeyValuePair<string, List<Binding>> kv in perFile)
            {
                if (!firstFile) sb.Append(',');
                firstFile = false;
                Str(sb, kv.Key);
                sb.Append(":{");
                bool first = true;
                foreach (Binding b in kv.Value)
                {
                    string tag = b.Tag.Value;      // a part can get a new tag when it respawns
                    if (string.IsNullOrEmpty(tag)) continue;
                    if (!first) sb.Append(',');
                    first = false;
                    Str(sb, tag);
                    sb.Append(':');
                    Entry(sb, b.Value);
                }
                sb.Append('}');
            }
            sb.Append('}');
        }

        static void AppendLive(StringBuilder sb)
        {
            sb.Append(",\"live\":{");
            bool firstLive = true;
            foreach (string[] l in LiveFsms)
            {
                PlayMakerFSM f = FindFsm(l[1], l[2]);
                if (f == null) continue;
                if (!firstLive) sb.Append(',');
                firstLive = false;
                Str(sb, l[0]);
                sb.Append(":{\"state\":");
                Str(sb, f.ActiveStateName);
                // "_on": the FSM really runs now; a sleeping one (car far away, engine off)
                // keeps old or default values that say nothing about the car
                sb.Append(",\"_on\":").Append(Running(f) ? "true" : "false");
                AppendVars(sb, f.FsmVariables);
                sb.Append('}');
            }
            // PlayMaker globals (EngineTemp and others the simulation FSMs read)
            sb.Append(firstLive ? "" : ",").Append("\"globals\":{\"state\":\"\",\"_on\":true");
            try { AppendVars(sb, FsmVariables.GlobalVariables); } catch { }
            sb.Append('}');
            sb.Append('}');
        }

        static void AppendVars(StringBuilder sb, FsmVariables v)
        {
            foreach (FsmFloat x in v.FloatVariables) { sb.Append(','); Str(sb, x.Name); sb.Append(':'); Num(sb, x.Value); }
            foreach (FsmInt x in v.IntVariables) { sb.Append(','); Str(sb, x.Name); sb.Append(':').Append(x.Value); }
            foreach (FsmBool x in v.BoolVariables) { sb.Append(','); Str(sb, x.Name); sb.Append(':').Append(x.Value ? "true" : "false"); }
        }

        static bool Running(PlayMakerFSM f)
        {
            return f != null && f.enabled && f.gameObject.activeInHierarchy
                && !string.IsNullOrEmpty(f.ActiveStateName);
        }

        static void Entry(StringBuilder sb, object val)
        {
            sb.Append("{\"type\":");
            if (val is FsmFloat) { sb.Append("\"FLOAT\",\"value\":"); Num(sb, ((FsmFloat)val).Value); }
            else if (val is FsmInt) sb.Append("\"INT\",\"value\":").Append(((FsmInt)val).Value);
            else if (val is FsmBool) sb.Append("\"BOOL\",\"value\":").Append(((FsmBool)val).Value ? "true" : "false");
            else { sb.Append("\"STRING\",\"value\":"); Str(sb, ((FsmString)val).Value); }
            sb.Append('}');
        }

        static void Num(StringBuilder sb, float f)
        {
            if (float.IsNaN(f) || float.IsInfinity(f)) sb.Append("null");
            else sb.Append(f.ToString("R", CultureInfo.InvariantCulture));
        }

        static void Str(StringBuilder sb, string s)
        {
            sb.Append('"');
            if (s != null)
                foreach (char c in s)
                {
                    if (c == '"' || c == '\\') sb.Append('\\').Append(c);
                    else if (c < ' ') sb.Append("\\u").Append(((int)c).ToString("x4"));
                    else sb.Append(c);
                }
            sb.Append('"');
        }

        static PlayMakerFSM FindFsm(string path, string name)
        {
            string[] parts = path.Split('/');
            GameObject root = GameObject.Find(parts[0]);
            if (root == null) return null;
            Transform t = root.transform;
            for (int i = 1; i < parts.Length && t != null; i++) t = t.Find(parts[i]);
            if (t == null) return null;
            PlayMakerFSM first = null;      // several FSMs can share a name: the running one wins
            foreach (PlayMakerFSM f in t.GetComponents<PlayMakerFSM>())
            {
                if (f.FsmName != name) continue;
                if (Running(f)) return f;
                if (first == null) first = f;
            }
            return first;
        }
    }
}
