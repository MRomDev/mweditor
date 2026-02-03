import os

class DataGroup:
    """Class for handling data grouping logic and configuration"""
    
    def __init__(self):
        # Default values (English/Technical)
        self.default_group_sufix_list = [
            "pos", "blt", "tgh", "wea", "dat", "ts", "tt", "aid", "dt1", 
            "cc", "mt", "d1", "rgb", "pt", "condition", "fluid", 
            "quantity", "colorid", "keys", "values", "transform"
        ]
        self.default_group_prefix_list = [
            "wiring", "corris", "bachglotz", "sorbet", "player", "gifu", "taxi"
        ]
        self.default_localization = {
            'fspoilera0': 'Front Spoiler A',
            'fspoilerb0': 'Front Spoiler B',
            'gearbox5spd': '5spd Trans(b)',
            'rim13steela0': 'Rim 13 Steel',
            'rim14golda0': 'Rim 14 Gold',
            'rim14octoa0': 'Rim 14 Octo',
            'rim14slota0': 'Rim 14 Slot',
            'rim14slxa0': 'Rim 14 Slx',
            'rim14spokeua0': 'Rim 14 Spoke Used',
            'rim14spokea0': 'Rim 14 Spoke',
            'rim14steelb0': 'Rim 14 Steel',
            'rim14steela0': 'Rim 14 Steel Offset',
            'rim14turbinea0': 'Rim 14 Turbine',
            'rim15alloystara0': 'Rim 15 Alloy Star',
            'rim15corrisracinga0': 'Rim 15 Corris Racing',
            'rim15rallya0': 'Rim 15 Rally',
            'rspoilerd0': 'Rear Spoiler D',
            'rspoilerc0': 'Rear Spoiler C',
            'rspoilerb0': 'Rear Spoiler B',
            'rspoilera0': 'Rear Spoiler A',
            'vin101': 'Engine Block',
            'vin102': 'Crankshaft(b)',
            'vin103': 'Piston(b)',
            'vin104': 'Main Bearing(b)',
            'vin105': 'Crankshaft Pulley',
            'vin106': 'Oilpan',
            'vin107': 'Timing Belt(b)',
            'vin108': 'Timing Belt Cover',
            'vin109': 'Auxiliary Shaft Sprocket',
            'vin110': 'Auxiliary Shaft(b)',
            'vin111': 'Cylinder Head',
            'vin113': '1bcarb',
            'vin114b': 'Exhaust Manifold(GT)',
            'vin114': 'Exhaust Manifold',
            'vin115': 'Camshaft(b)',
            'vin116': 'Camshaft Sprocket',
            'vin117': 'Rocker(b)',
            'vin118': 'Rocker Cover',
            'vin119': 'Rear Plate',
            'vin120': 'Flywheel',
            'vin121': 'Clutch Disk(b)',
            'vin122': 'Pressure Plate',
            'vin123': 'Clutch Cover Plate',
            'vin124': '4spd Trans(b)',
            'vin125': 'Fuel Pump(b)',
            'vin126': 'Water Pump(b)',
            'vin127': 'Water Pump Pulley',
            'vin128': 'Thermostat Housing',
            'vin129': 'Thermostat(b)',
            'vin130': 'Starter(b)',
            'vin131': 'Distributor(b)',
            'vin132': 'Oil Pump(b)',
            'vin133': 'Alternator(b)',
            'vin134': 'Headgasket(b)',
            'vin135': 'Air Filter',
            'vin136': 'Automatic Gearbox',
            'vin137': 'Fan',
            'vin138': 'Flexplate',
            'vin201': 'Radiator(b)',
            'vin202': 'Radiator Hose Top',
            'vin203': 'Radiator Hose Bottom',
            'vin204': 'Fuel Tank',
            'vin205': 'Wiper Motor(b)',
            'vin206': 'Power Brake(b)',
            'vin207': 'Power Brake Lines',
            'vin208': 'Clutch Cable(b)',
            'vin209': 'Steering Rack(b)',
            'vin210': 'Steering Shaft',
            'vin211': 'Steering Column',
            'vin212': 'Ignition Coil(b)',
            'vin213b': 'Front Exhaust Pipe Short',
            'vin213': 'Front Exhaust Pipe Long',
            'vin214': 'Rear Exhaust Pipe',
            'vin215': 'Heater Box(b)',
            'vin216': 'Heater Hose (Inlet)',
            'vin217': 'Heater Hose (Outlet)',
            'vin218': 'Gearbox Carrier',
            'vin219': 'Exhaust Muffler',
            'vin220': 'Brake Master Cylinder',
            'vin221': 'Brake Lines',
            'vin301': 'Front Lower Control Arm',
            'vin302': 'Front Upper Control Arm',
            'vin305': 'Front Left Brake Assembly',
            'vin306': 'Front Right Brake Assembly',
            'vin307': 'Front Link Left',
            'vin308': 'Front Link Right',
            'vin309': 'Rear Lower Control Arm',
            'vin310': 'Rear Upper Control Arm',
            'vin311': 'Rear Axle',
            'vin312': 'Front Shock Absorber(b)',
            'vin313': 'Rear Shock Absorber(b)',
            'vin315': 'Driveshaft(b)',
            'vin319': 'Spring',
            'vin401': 'Front Left Headlight',
            'vin402': 'Front Right Headlight',
            'vin403': 'Rear Light Right',
            'vin404': 'Rear Light Left',
            'vin405c': 'Front Bumper(GT)',
            'vin405b': 'Front Bumper With Plastic(LX)',
            'vin405': 'Front Bumper Triangular Steel(L)',
            'vin406b': 'Rear Bumper With Plastic(LX)',
            'vin406': 'Rear Bumper Steel(L)',
            'vin407': 'Door Left',
            'vin408': 'Door Right',
            'vin409': 'Fender Right',
            'vin410': 'Fender Left',
            'vin411': 'Hood',
            'vin412c': 'Trunk(GT)',
            'vin412b': 'Trunk Normal',
            'vin412': 'Trunk With Black Line',
            'vin413d': 'Radiator Grille Large Painted(GT)',
            'vin413c': 'Radiator Grille With Triangular Piece(SLX)',
            'vin413b': 'Grille Chrome/Black(LX)',
            'vin413': 'Grille Painted Black(L)',
            'vin501': 'Pedal Box Manual',
            'vin502b': 'Gear Lever(GT)',
            'vin502': 'Gear Lever 4spd',
            'vin503': 'Hand Brake Lever',
            'vin504b': 'Steering Wheel(SLX/GT)',
            'vin504': 'Steering Wheel(L/LX)',
            'vin505': 'Dashboard',
            'vin506c': 'Inst. Panel With Tacho(SLX/GT)',
            'vin506b': 'Inst. Panel With Clock(LX/SLX)',
            'vin506': 'Inst. Panel(L)',
            'vin507': 'Radio',
            'vin508': 'Dash Top Cover',
            'vin509': 'Dash Bottom Cover',
            'vin510': 'Column Shroud Left',
            'vin511': 'Column Shroud Right',
            'vin512': 'Parcel Shelf',
            'vin513b': 'Driver Seat Bucket',
            'vin513': 'Driver Seat',
            'vin514b': 'Passenger Seat Bucket',
            'vin514': 'Passenger Seat',
            'vin515': 'Rear Seat Bench',
            'vin516': 'Rear Seat Back',
            'vin517': 'Fresh Air Duct',
            'vin518': 'Ventilation Box',
            'vin519': 'Pedal Box Automatic',
            'vin520': 'Shifter Automatic',
            'vin521': 'Center Console'
        }
        
        self.default_group_sufix_list = [
            "pos", "blt", "tgh", "wea", "dat", "ts", "tt", "aid", "dt1", 
            "cc", "mt", "d1", "rgb", "pt", "condition", "fluid", 
            "quantity", "colorid", "keys", "values", "transform"
        ]
        self.default_group_prefix_list = [
            "wiring", "corris", "bachglotz", "sorbet", "player", "gifu", "taxi"
        ]
        # Huge default_localization dict skipped for brevity in replacement but retained in file via careful range replacement or full rewrite.
        # It's cleaner to keep the dict here for now or move it? 
        # I'll rely on the existing big dict staying there.
        # But wait, replace_file_content replaces the BLOCK.
        # I need to carefuly select the block. The methods are at the end.
        # The fields init is at top.

        # Let's import ConfigManager first
        from .config_manager import ConfigManager
        self.config_manager = ConfigManager()
        
        # Load values from config
        self.group_prefix_list = self.config_manager.get_prefixes()
        self.group_sufix_list = self.config_manager.get_suffixes()
        self.localization_map = self.config_manager.localization
        
        # We need to merge defaults if config empty? ConfigManager handles that mostly
        if not self.localization_map:
            self.localization_map = self.default_localization
            
        self.map_settings = self.config_manager.map_settings

    # Removed load_config, create_default_config, parse_config methods entirely as they are now in ConfigManager
    
    def translate_vin(self, key):
        """Translates VIN or key using loaded localization"""
        # 1. Direct match
        global_id, local_id = self.process_vin_data(key)
        if global_id.lower() in self.localization_map:
            return f"{self.localization_map[global_id.lower()]} {local_id}"
        
        # 2. Check parts (like vin101_weiss)? 
        # For now simple match. 
        # MWCE uses "grouping aliases" for this too.
        
        return key
    def process_vin_data(self, key):
        global_id = ""
        local_id = ""
        clean_key = ""
        # 1. Filter: must end with "wea" (case insensitive)
        if key.lower().endswith("wea"):
            clean_key = key[:-3]
        else:
            clean_key = key
        # 2. Logic for VIN types
        if key.upper().startswith("VIN"):
            # Check if 7th char (index 6) is letter
            # First check if string has 7 chars
            if len(clean_key) >= 7 and clean_key[6].isalpha():
                split_idx = 7  # Тип vin506c
                #print(1)
            else:
                split_idx = 6  # Type vin117
                # print(2)
                
            global_id = clean_key[:split_idx]
            local_id = clean_key[split_idx:]
            
        # 3. Logic for all other types (e.g. FSPOILER)
        else:
            # print(3)
            idx = len(clean_key)
            while idx > 0 and clean_key[idx-1].isdigit():
                idx -= 1
            global_id = clean_key[:idx]
            local_id = clean_key[idx:]
            
        
        return global_id, local_id
    def group_data(self, data):
        """Groups data based on suffixes and prefixes"""
        grouped_names = {}
        ungrouped_names = list(data.keys())
        
        sufix_grouped, sufix_ungrouped = self._group_sufix(ungrouped_names)
        prefix_grouped, prefix_ungrouped = self._group_prefix(sufix_ungrouped)
        grouped_data = {**sufix_grouped, **prefix_grouped}     
        return grouped_data, prefix_ungrouped

    def _group_sufix(self, ungrouped_names):
        """Checks if key matches any suffix"""
        sufix_grouped = {}
        ungrouped_names_temp = ungrouped_names.copy()
        
        # First ensure suffix list is sorted by length DESC to match longest suffix first
        sorted_suffixes = sorted(self.group_sufix_list, key=len, reverse=True)

        for ungrouped_name in ungrouped_names_temp:
            lower_key = ungrouped_name.lower()
            matched = False
            for suffix in sorted_suffixes:
                if lower_key.endswith(suffix):
                    base_name = ungrouped_name[:-len(suffix)]
                    # Remove trailing underscore if present? optional
                    
                    if base_name not in sufix_grouped:
                        sufix_grouped[base_name] = [ungrouped_name]
                    else:
                        sufix_grouped[base_name].append(ungrouped_name)
                    
                    if ungrouped_name in ungrouped_names:
                         ungrouped_names.remove(ungrouped_name)
                    matched = True
                    break # Only match one suffix
            
            # If not matched by suffix check logic in original code regarding "startswith(key)"?
            # The original code had a second pass grouping by common starts. 
            # We can keep it if needed, but strictly suffix/prefix is safer for now.
        
        # Original code had a block dealing with grouping remainders by existing keys.
        # Restoring that logic:
        sufix_grouped_keys = list(sufix_grouped.keys())
        for key in sufix_grouped_keys:
            ungrouped_names_temp = ungrouped_names.copy()
            for name in ungrouped_names_temp:
                if name.startswith(key):
                     sufix_grouped[key].append(name)
                     ungrouped_names.remove(name)

        return sufix_grouped, ungrouped_names

    def _group_prefix(self, ungrouped_names):
        """Checks if key matches any prefix"""
        prefix_grouped = {}
        ungrouped_names_temp = ungrouped_names.copy()
        
        for ungrouped_name in ungrouped_names_temp:
            lower_key = ungrouped_name.lower()
            for prefix in self.group_prefix_list:
                if lower_key.startswith(prefix):
                    if prefix not in prefix_grouped:
                        prefix_grouped[prefix] = [ungrouped_name]
                    else:
                        prefix_grouped[prefix].append(ungrouped_name)
                    
                    if ungrouped_name in ungrouped_names: # Check existence before remove
                        ungrouped_names.remove(ungrouped_name)
                    break
        
        # Cleanup groups with only 1 item? 
        # Original code did this.
        prefix_grouped_keys = list(prefix_grouped.keys())
        for key in prefix_grouped_keys:
            if len(prefix_grouped[key]) <= 1:
                # Move back to ungrouped?
                 # Actually if it matched a known prefix, we might want to keep it grouped?
                 # But original code said: if len > 1 keep, else pop (meaning correct, back to ungrouped effectively? 
                 # wait, popping from dict drops it. Item is already removed from ungrouped_names. 
                 # So popping it deletes it from list entirely? NO. 
                 # Original code: ungrouped_names.remove(name) happens inside loop.
                 # If we pop key, we lose the item references! 
                 # We must add them back to ungrouped_names.
                items = prefix_grouped.pop(key)
                ungrouped_names.extend(items)

        return prefix_grouped, ungrouped_names
