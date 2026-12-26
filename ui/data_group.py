import os
from ui.localization import default_localization, process_vin_data, translate_vin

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
        self.default_localization = default_localization
        
        # Let's import ConfigManager first
        from .config_manager import ConfigManager
        self.config_manager = ConfigManager()
        
        # Load values from config
        self.group_prefix_list = self.config_manager.get_prefixes()
        self.group_sufix_list = self.config_manager.get_suffixes()
        # Names from mwe.ini (section Localization) EXTEND the built-in name base; before,
        # one entry there replaced all built-in names.
        self.localization_map = self.config_manager.localization
        from ui import names
        names.set_overrides(self.localization_map)

        self.map_settings = self.config_manager.map_settings

    def translate_vin(self, key):
        """Display name of a save key (one name base: ui/names.py)"""
        from ui import names
        return names.display_name(key)

    def process_vin_data(self, key):
        return process_vin_data(key)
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
