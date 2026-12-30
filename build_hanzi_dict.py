import zipfile, xml.etree.ElementTree as ET, json, re, os
from collections import defaultdict

ODS_PATH = r"C:\Users\User\.gemini\antigravity\scratch\taiyu-c1-mobile\moe_opendata\kautian.ods"
BASE = r"C:\Users\User\.gemini\antigravity\scratch\taiyu-c1-mobile"

T_NS = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
O_NS = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"

def parse_ods(path, target_sheets):
    data = {s: [] for s in target_sheets}
    with zipfile.ZipFile(path) as z:
        with z.open("content.xml") as f:
            cur = None
            keep = False
            for event, elem in ET.iterparse(f, events=("start", "end")):
                if event == "start" and elem.tag == T_NS + "table":
                    cur = elem.attrib.get(T_NS + "name", "")
                    keep = cur in target_sheets
                elif event == "end" and elem.tag == T_NS + "table-row":
                    if keep:
                        row = []
                        for c in elem.findall(T_NS + "table-cell"):
                            rep = int(c.attrib.get(T_NS + "number-columns-repeated", 1))
                            if rep > 25: continue
                            txt = "".join(c.itertext()).strip() or c.attrib.get(O_NS + "value", "").strip()
                            row.extend([txt] * rep)
                        if any(row):
                            data[cur].append(row)
                    elem.clear()
    return data

sheets = parse_ods(ODS_PATH, {"詞目", "義項", "異用字", "漢字羅馬字對應"})

single_by_id = {}
for row in sheets["詞目"][1:]:
    if len(row) < 4: continue
    cid, ctype, hz, tl = row[0], row[1], row[2], row[3]
    hz_c = re.sub(r"【[^】]+】", "", hz).strip()
    if len(hz_c) == 1 and tl:
        # Skip surname-only rows (they start with uppercase Tâi-lô like Tsuí) if we want clean lexical entries first
        is_surname = (ctype == "附錄" or (len(tl) > 0 and tl[0].isupper() and "【" not in tl))
        single_by_id[cid] = {
            "ch": hz_c, "tl": tl.strip(), "is_surname": is_surname, "defs": [], "alts": []
        }

for row in sheets["義項"][1:]:
    if len(row) < 4: continue
    cid, pos, gloss = row[0], row[2], row[3]
    if cid in single_by_id and gloss:
        g = gloss.strip()
        if "百家姓" in g:
            single_by_id[cid]["is_surname"] = True
            continue
        if len(g) > 38:
            g = g[:37] + "…"
        if len(single_by_id[cid]["defs"]) < 2:
            single_by_id[cid]["defs"].append(f"({pos}){g}" if pos else g)

for row in sheets["異用字"][1:]:
    if len(row) < 3: continue
    cid, alt = row[0], row[2].strip()
    if cid in single_by_id and alt and alt != single_by_id[cid]["ch"]:
        if alt not in single_by_id[cid]["alts"]:
            single_by_id[cid]["alts"].append(alt)

# Compact char_map:
# If character has single-char 詞目 entries: ch -> [[tl, defStr] or [tl, defStr, altStr], ...]
# If character only appears in 漢字羅馬字對應: ch -> "tl1 / tl2" (compact string!)
char_map = {}
grouped = defaultdict(list)
seen_tl = defaultdict(set)

for e in single_by_id.values():
    if e["is_surname"]:
        continue
    ch, tl = e["ch"], e["tl"]
    if tl in seen_tl[ch]:
        continue
    seen_tl[ch].add(tl)
    def_str = "；".join(e["defs"]) if e["defs"] else ""
    alt_str = "、".join(e["alts"][:3])
    rec = [tl, def_str]
    if alt_str:
        rec.append(alt_str)
    grouped[ch].append(rec)

for ch, recs in grouped.items():
    char_map[ch] = recs

extra_readings = defaultdict(list)
for row in sheets["漢字羅馬字對應"][1:]:
    if len(row) < 2: continue
    ch, tl = row[0].strip(), row[1].strip()
    if len(ch) == 1 and tl and not ch.startswith("-") and not tl.startswith("-"):
        if ch not in char_map and tl not in extra_readings[ch] and len(extra_readings[ch]) < 4:
            extra_readings[ch].append(tl)

for ch, tls in extra_readings.items():
    char_map[ch] = " / ".join(tls)

out_path = os.path.join(BASE, "hanzi_dict.js")
with open(out_path, "w", encoding="utf-8") as f:
    f.write("window.HANZI_DICT = " + json.dumps(char_map, ensure_ascii=False, separators=(",", ":")) + ";\n")

print(f"Total single chars: {len(char_map)} (rich: {len(grouped)}, compound-only: {len(extra_readings)})")
print(f"Wrote compact {out_path} ({os.path.getsize(out_path)/1024:.1f} KB)")
