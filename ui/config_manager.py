import os

class ConfigManager:
    """Manages configuration loading/saving for mwe.ini"""
    
    def __init__(self, filename="mwe.ini"):
        self.filename = filename
        self.map_settings = {
            "marker_size_landmarks": "4",
            "marker_size_carparts": "4",
            "marker_size_rest": "4",
            "hover_merge_distance": "6.0"
        }
        self.prefixes = []
        self.suffixes = []
        self.localization = {}
        self.locations = []
        
        # Defaults
        self.default_prefixes = [
            "wiring", "corris", "bachglotz", "sorbet", "player", "gifu", "taxi"
        ]
        self.default_suffixes = [
            "pos", "blt", "tgh", "wea", "dat", "ts", "tt", "aid", "dt1", 
            "cc", "mt", "d1", "rgb", "pt", "condition", "fluid", 
            "quantity", "colorid", "keys", "values", "transform"
        ]
        # Localization defaults can be passed in or stored here, 
        # but to avoid duplication I'll initialize empty and rely on load or set_defaults calls if needed,
        # or better: we can move the giant dict here if it truly belongs to config defaults.
        # User said "move work with ini file from data_group", so the file IO logic is key.
        # DataGroup has the giant default_localization dict. I should probably move it too? 
        # Or keep it in DataGroup as "Application Defaults" and ConfigManager just handles the file?
        # The prompt says "move work with ini file ... and add functions to work with it".
        # I'll enable read/write. I won't copy the huge dict here unless necessary to simplify DataGroup.
        # Let's keep the huge dict in DataGroup for now to minimalize diff, but ConfigManager will hold the loaded values.
        
        self.load_config()

    def load_config(self):
        """Load configuration from file or create defaults"""
        if not os.path.exists(self.filename):
            self.create_default_config()
        
        self.parse_config()

    def create_default_config(self, default_localization=None):
        """Creates config file with default values"""
        try:
            with open(self.filename, "w", encoding="utf-8") as f:
                f.write('// ==========================================~-\n')
                f.write('// MWC Editor Configuration File\n')
                f.write('// ==========================================~-\n\n')
                
                f.write('#"Settings"\n')
                f.write('// Map visual settings\n')
                for k, v in self.map_settings.items():
                    f.write(f'"{k}" "{v}"\n')
                f.write('\n')
                
                f.write('#"Prefixes"\n')
                def_p = self.default_prefixes
                for p in def_p:
                    f.write(f'"{p}"\n')
                f.write('\n')

                f.write('#"Suffixes"\n')
                def_s = self.default_suffixes
                for s in def_s:
                    f.write(f'"{s}"\n')
                f.write('\n')

                f.write('#"Localization"\n')
                f.write('// "Key" "Localized Name"\n')
                if default_localization:
                    for k in default_localization.keys():
                        f.write(f'"{k}" "{default_localization[k]}"\n')
                f.write('\n')
                
                f.write('#"Locations"\n')
                # Defaults
                f.write('// "Name" "x, y, z" "relevant"\n')
                f.write('"Garage Table" "-14.3, 2, 1.5" "1"\n')
                f.write('"Apartment"		     "-1283, 1, 1083"	"1"\n')
                f.write('"Apt. Kitchen Table" "-1289, 1.5, 1077"\n')
                f.write('"Apt. Driveway"		 "-1284, 1, 1101"\n')
                f.write('"Parents Home"		"-6, 0.5, 10"		"1"\n')
                f.write('"Parents Garage Table"	"-14.3, 2, 1.5"\n')
                f.write('"Parents Kitchen Table"	"-10, 0.3, 6"\n')
                f.write('"Parents Driveway"  "-16.2, 4, 11"\n')
                f.write('"PSK Station"		"-1727, 4, 943"		"1"\n')
                f.write('"Teimo\'s Pub"		"-1554, 4, 1174"	"1"\n')
                f.write('"Repair Shop"		"1553, 7, 723" 		"1"\n')
                f.write('"Rivet/Firewood"	"1923, 5, -420"		"1"\n')
                f.write('"Ventti House"		"-173, -3, 1021"	"1"\n')
                f.write('"Drag Strip"		"-1295, 4, -940"	"1"\n')
                f.write('"Sirkka\'s House"	"451, 4, -1333"		"1"\n')
                f.write('"Nursing Home"	    "1480, 4, 1243"		"1"\n')
                f.write('"Dirt Track"		"-284, 4, -813"		"1"\n')
                f.write('"Ice Track"			"-1211, -4, 817"	"1"\n')
                f.write('"Graveyard"			"-1454, 7, 1145"	"1"\n')
                f.write('"Inspection"		"-1533, 7, 1251"	"1"\n')
                f.write('"Jouko\'s house"		"1944, 8, -224"		"1"\n')
                f.write('"Sewage Treatment"	"-1503, 6, 1345"	"1"\n')
                f.write('"Landfill"			"-787, 15, -645"	"1"\n')
                f.write('"Strawberry Field"	"-1206, 2, -617"	"1"\n')
                f.write('"Cottage"			"-851, 3, 513"		"1"\n')
                f.write('"Railroad Crossing" "1010, 0, -737.9"\n')
                f.write('"Sports Ground"		"-1266, 4, 1186"	"1"\n')
                f.write('"Ski Hill"			"-2026, 71, -117"	"1"\n')
                f.write('"Compost"			"0, 4, 0"\n')
                f.write('"Grain silos"		"-767, 8, 1690"		"1"\n')
                f.write('"Antenna"			"-330, 5, 1371"		"1"\n')
                f.write('"Dance Pavilion" 	"462, 10, 1333"		"1"\n')
                f.write('"Mansion"			"1360, 9, 796"		"1"\n')
                f.write('"Teimo\'s House"		"-877, 9, 1240"		"1"\n')
                f.write('"Toilet Island"		"-838.5, -2, 507"	"1"\n')
                f.write('"Toilet Fleetari"	"1566, 5, 720"		"1"\n')
                f.write('"Toilet Landfill"	"-780, 13, -647"	"1"\n')
                f.write('"Toilet Teimo"		"-1549, 4, 1188"	"1"\n')
                f.write('"Septic Tank 1"		"-1300, 2, 1134"	"1"\n')
                f.write('"Septic Tank 2"		"-1357, 3, 1208"	"1"\n')
                f.write('"Septic Tank 3"		"1582, 4.5, 661"	"1"\n')
                f.write('"Septic Tank 4"		"1528, 5, 722"		"1"\n')
                f.write('"Septic Tank 5"		"1883, -3, -783"	"1"\n')
                f.write('"Woodshed"			"55, 0.5, -80"		"1"\n')
                f.write('"Home Fashion LTD"	"2183, 0, -493"		"1"\n')
                f.write('"School"			"-1373, 6.5, 1264"	"1"\n')
                f.write('"Toivo\'s House"		"22.5, 0.5, -41"	"1"\n')
                f.write('"Well Mansion"		"1367, 8, 786"		"1"\n')
                f.write('"Well Ventti"		"-180, -3, 1011"	"1"\n')
                f.write('"Well Sirkka"		"447, -3, -1340"	"1"\n')
                f.write('"Well Jouko"		"1936, 8, -230"		"1"\n')
                f.write('"Well Island"		"-850, -1, 498" 	"1"\n')
                f.write('"Well Strawberry"	"-1257, 1, -582" 	"1"\n')
                f.write('"Well Kesselinpera" "1864, -3, -791"	"1"\n')
                f.write('"Well Perajarvi" 	"-1472, 1.5, 1087"	"1"\n')
                f.write('"Tohvakka Farm"		"-839, 2.5, 1333"	"1"\n')
                f.write('\n')
                f.write('#"Event_Timetable"\n')
                f.write('"PSK"					 "00 - 24"		"Any"\n')
                f.write('"Sunrise"				 "07 - 09"		"Any"\n')
                f.write('"Jokke kilju hours (?)"	 "06 - 22"		"Any"\n')
                f.write('"Repair shop"			 "08 - 16"		"Mon - Fri"\n')
                f.write('"Inspection Office"		 "08 - 16"		"Mon - Fri"\n')
                f.write('"Sewage Treatment"		 "08 - 16"		"Mon - Fri"\n')
                f.write('"Rally 1st day (?)"		 "10 - 18"		"Sat"\n')
                f.write('"Rally 2nd day (?)"		 "10 - 18"		"Sun"\n')
                f.write('"Teimo\'s Restaurant"	 "10 - 20"		"Mon - Sat"\n')
                f.write('"Teimo\'s Pub"			 "20 - 02"		"Mon - Sat"\n')
                f.write('"Taxi Meeting"			 "12 - 13"		"Any"\n')
                f.write('"Futufon Job"			 "07 - 17"		"Mon - Fri"\n')
                f.write('"Sunset"				 "15 - 17"		"Any"\n')
        except Exception as e:
            print(f"Error creating default config: {e}")

    def parse_config(self):
        """Parses ini file"""
        self.prefixes = []
        self.suffixes = []
        self.localization = {}
        self.locations = []
        # Reset settings to defaults before parse?
        # self.map_settings = ... (already set in __init__)
        
        try:
            with open(self.filename, "r", encoding="utf-8") as f:
                lines = f.readlines()
                current_section = None
                
                for line in lines:
                    line = line.strip()
                    if not line or line.startswith("//"):
                        continue
                    
                    if line.startswith('#"'):
                        current_section = line[2:-1]
                        continue
                    
                    parts = [p for p in line.split('"') if p.strip()]
                    
                    if current_section == "Prefixes" and parts:
                        self.prefixes.append(parts[0])
                    elif current_section == "Suffixes" and parts:
                        self.suffixes.append(parts[0])
                    elif current_section == "Localization" and len(parts) >= 2:
                        self.localization[parts[0]] = parts[1]
                    elif current_section == "Settings" and len(parts) >= 2:
                        self.map_settings[parts[0]] = parts[1]
                    elif current_section == "Locations" and len(parts) >= 2:
                        # "Name" "x, y, z" "visible"
                        name = parts[0]
                        coords_str = parts[1]
                        visible = "1"
                        if len(parts) > 2:
                            visible = parts[2]
                        
                        self.locations.append({
                            "name": name,
                            "coords": coords_str,
                            "visible": visible
                        })
                        
            # Fallbacks
            if not self.prefixes:
                self.prefixes = self.default_prefixes
            if not self.suffixes:
                self.suffixes = self.default_suffixes
                
        except Exception as e:
            print(f"Error parsing config: {e}")
            self.prefixes = self.default_prefixes
            self.suffixes = self.default_suffixes

    # Public API to work with config
    def get_setting(self, key, default=None):
        return self.map_settings.get(key, default)

    def set_setting(self, key, value):
        self.map_settings[key] = str(value)
        self.save_config()

    def get_prefixes(self):
        return self.prefixes

    def get_suffixes(self):
        return self.suffixes
    
    def get_localization(self, key):
        return self.localization.get(key, None)
    
    def get_locations(self):
        return self.locations

    def add_localization(self, key, value):
        self.localization[key] = value
        self.save_config()

    def get_raw_section(self, section_name):
        """Returns list of raw strings from a section without parsing"""
        lines_out = []
        try:
            with open(self.filename, "r", encoding="utf-8") as f:
                lines = f.readlines()
                in_section = False
                
                for line in lines:
                    stripped = line.strip()
                    if stripped.startswith('#"'):
                        current = stripped[2:-1]
                        if current == section_name:
                            in_section = True
                            continue
                        elif in_section:
                            # End of our section (start of next)
                            break
                    
                    if in_section:
                        if stripped and not stripped.startswith("//"):
                            lines_out.append(stripped)
        except Exception:
            pass
        return lines_out

    def save_config(self):
        """Save current state to file"""
        # Logic similar to create_default_config but using current state
        self.create_default_config(self.localization)

