"""The list of save entries as a tree: a part kind with its instances under it.

    14" Wheel (SLX) [8]          <- the kind: its counter key RIM14SLXa0 (value: how many)
        14" Wheel (SLX) 01       <- an instance: RIM14SLXa01 (its values in the table)
        ...

A key is an instance of a kind when the kind's key is in the save too and the instance key is
the kind's key followed by digits only (VIN2041 under VIN204, RIM14SLXa01 under RIM14SLXa0).
The shortest such key wins, so VIN40710 goes under VIN407, not under its instance VIN4071, and
only a counter (a key with an INT value of its own) is a kind.
Entries without instances stay single rows.
"""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QTreeWidget, QTreeWidgetItem


def build_groups(keys_by_name, is_kind=None):
    """keys_by_name {list name: save key or group key} -> [(name, [instance names])] sorted by
    name (case ignored); instances sorted by their number. is_kind(key): whether a key can be a
    kind (the counter: its own value is an INT); without it, any key can. Instances whose counter is
    not in the save stay single rows: VIN506C1 must not take VIN506C10 as its instance."""
    by_key = {str(k): n for n, k in keys_by_name.items()}
    keys = sorted(by_key, key=len)
    children = {}
    parent_of = {}
    for k in keys:
        for i in range(1, len(k)):
            p = k[:i]
            if p in by_key and k[i:].isdigit() and p not in parent_of and (is_kind is None or is_kind(p)):
                parent_of[k] = p
                children.setdefault(p, []).append(k)
                break
    # variants with no counter of their own (the game counts VIN412B1..11 under VIN412): rows
    # whose keys share a base that has a digit and ends in a letter, then a number, form a group
    # of their own with a made-up kind row (not an entry: nothing to show in the table)
    import re
    families = {}
    for k in keys:
        if k in parent_of or k in children:
            continue
        m = re.fullmatch(r"(.*\d.*[A-Za-z])(\d+)", k)
        if m:
            families.setdefault(m.group(1), []).append(k)
    out = []
    grouped = set()
    for base, ks in families.items():
        if len(ks) < 2:
            continue
        ks.sort(key=lambda c: (len(c), c))
        label = re.sub(r"\s+\d+$", "", by_key[ks[0]])
        if label in keys_by_name:
            label = f"{label} ({base})"
        out.append((label, [by_key[c] for c in ks]))
        grouped.update(ks)
    for k, name in by_key.items():
        if k in parent_of or k in grouped:
            continue
        kids = sorted(children.get(k, []), key=lambda c: (len(c), c))
        out.append((name, [by_key[c] for c in kids]))
    out.sort(key=lambda g: g[0].lower())
    return out


def attach_params(nav):
    """Values that belong to an instance join its entries: juiceconcentrate10ContainsJuice and
    juiceconcentrate10KiljuAlc go with juiceconcentrate10, VIN1010PTT (the entry VIN1010P) with
    the engine block VIN1010 (the instance key ends in a digit, the rest is letters only and starts with
    a capital; the longest such instance wins). Only single values or entries made of their own
    key's values move. nav is MainWindow.dataNavigator {name: {"key", "entries"}}, changed in
    place."""
    owners = {str(v["key"]): n for n, v in nav.items() if str(v["key"])[-1:].isdigit()}
    if not owners:
        return nav
    longest = max(len(k) for k in owners)
    for name in list(nav):
        v = nav[name]
        key = str(v["key"])
        if not v["entries"] or not all(str(e).startswith(key) for e in v["entries"]):
            continue
        for i in range(min(len(key) - 1, longest), 0, -1):
            owner = owners.get(key[:i])
            if owner is not None and owner != name and owner in nav and key[i].isupper() \
                    and key[i:].isalpha():          # VIN412B3 is a variant of VIN412, not its value
                nav[owner]["entries"] = list(nav[owner]["entries"]) + list(v["entries"])
                del nav[name]
                break
    return nav


def kind_label(name, count):
    """The kind row: its name without the counter's " 0" and how many instances it has."""
    base = name[:-2] if name.endswith(" 0") else name
    return f"{base} [{count}]"


class EntryItem(QTreeWidgetItem):
    """A row; text() gives the entry's list name (the key of MainWindow.dataNavigator) even
    when the row shows a different label (kind rows), so code written for the flat list works."""

    def __init__(self, name, label=None):
        super().__init__([label or name])
        self.name = name
        self.setToolTip(0, label or name)

    def text(self, column=0):
        return self.name


class EntryTree(QTreeWidget):
    """QTreeWidget with the few QListWidget calls MWE uses (addItem, count, item, findItems)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setHeaderHidden(True)
        self.setColumnCount(1)
        self.setIndentation(16)
        self.setUniformRowHeights(True)
        self.setExpandsOnDoubleClick(True)

    def drawBranches(self, painter, rect, index):
        """The themes style the branch area without arrows: draw a small one for kinds."""
        super().drawBranches(painter, rect, index)
        item = self.itemFromIndex(index)
        if item is None or item.childCount() == 0:
            return
        from PyQt5.QtCore import QPointF
        from PyQt5.QtGui import QPolygonF
        s = 4.0
        cx = rect.right() - self.indentation() / 2.0
        cy = rect.center().y() + 0.5
        if item.isExpanded():
            pts = [QPointF(cx - s, cy - s / 2), QPointF(cx + s, cy - s / 2), QPointF(cx, cy + s / 2 + 1)]
        else:
            pts = [QPointF(cx - s / 2, cy - s), QPointF(cx + s / 2 + 1, cy), QPointF(cx - s / 2, cy + s)]
        painter.save()
        painter.setRenderHint(painter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(self.palette().text().color())
        painter.drawPolygon(QPolygonF(pts))
        painter.restore()

    def addItem(self, name):
        it = EntryItem(name)
        self.addTopLevelItem(it)
        return it

    def add_group(self, name, instances, expanded=False):
        top = EntryItem(name, kind_label(name, len(instances)) if instances else None)
        self.addTopLevelItem(top)
        for c in instances:
            top.addChild(EntryItem(c))
        if expanded and instances:
            top.setExpanded(True)
        return top

    def _all(self):
        out = []

        def walk(it):
            out.append(it)
            for i in range(it.childCount()):
                walk(it.child(i))
        for i in range(self.topLevelItemCount()):
            walk(self.topLevelItem(i))
        return out

    def count(self):
        return len(self._all())

    def item(self, i):
        items = self._all()
        return items[i] if 0 <= i < len(items) else None

    def findItems(self, text, flags=Qt.MatchExactly, column=0):
        """Rows whose list name matches (like QListWidget.findItems), at any depth."""
        items = self._all()
        if flags & Qt.MatchContains:
            return [it for it in items if text.lower() in it.name.lower()]
        return [it for it in items if it.name == text]


def export_text(tree, nav, data):
    """The entries list as text, for finding what does not group (Tools > Export Entry List, test
    builds and source only). tree: the EntryTree as shown (the search applies); nav:
    MainWindow.dataNavigator; data: the open values {key: {"type", "value"}}."""
    import re
    from collections import defaultdict

    def describe(name):
        v = nav.get(name)
        if v is None:                      # a single value shown for a search
            d = data.get(name) or {}
            return f"key={name}  {d.get('type', '?')}"
        key, entries = str(v["key"]), v["entries"]
        d = data.get(key)
        own = f"  {d['type']}" + (f"={d['value']}" if d["type"] in ("INT", "BOOL", "FLOAT", "STRING") else "") \
            if d else ""
        if entries == [key]:
            return f"key={key}{own}"
        tails = [e[len(key):] if e.startswith(key) else e for e in entries]
        return f"key={key}{own}  entries={len(entries)}: " + " ".join(t or "(self)" for t in tails)

    tops = [tree.topLevelItem(i) for i in range(tree.topLevelItemCount())]
    kinds = [t for t in tops if t.childCount()]
    out = [f"# MWE entry list: {len(tops)} rows in the list, {len(kinds)} kinds with instances, "
           f"{len(nav)} entries, {len(data)} save keys",
           "# [K] kind (counter) with its instances [I]; [S] a row of its own", ""]
    singles = []
    for t in tops:
        if t.childCount():
            out.append(f"[K] {t.data(0, 0)}    {describe(t.name)}")
            for i in range(t.childCount()):
                c = t.child(i)
                out.append(f"    [I] {c.name}    {describe(c.name)}")
        else:
            out.append(f"[S] {t.name}    {describe(t.name)}")
            singles.append(str(nav[t.name]["key"]) if t.name in nav else t.name)

    # rows of their own that look like a family: the same key without its digits / capital tail
    fam = defaultdict(list)
    for k in singles:
        base = re.sub(r"\d+$", "", k)
        base = re.sub(r"\d+[A-Z][A-Za-z]*$", "", base) or base
        base = re.sub(r"[A-Z][a-z]+$", "", base) or base
        fam[base.lower()].append(k)
    fam = {b: ks for b, ks in fam.items() if len(ks) > 1}
    out += ["", f"# Suspects: {len(fam)} families of rows of their own that look related "
                f"({sum(len(v) for v in fam.values())} rows)"]
    for b in sorted(fam, key=lambda b: (-len(fam[b]), b)):
        ks = sorted(fam[b], key=lambda k: (len(k), k))
        out.append(f"{b}*  ({len(ks)}): " + ", ".join(ks[:12]) + (" ..." if len(ks) > 12 else ""))
    return "\n".join(out) + "\n"
