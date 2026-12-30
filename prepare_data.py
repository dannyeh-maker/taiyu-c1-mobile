import json, re, os

BASE = r"C:\Users\User\.gemini\antigravity\scratch\taiyu-c1-mobile"

with open(os.path.join(BASE, "raw_entries.json"), "r", encoding="utf-8") as f:
    raw = json.load(f)

with open(os.path.join(BASE, "c1_content.js"), "r", encoding="utf-8") as f:
    c1_text = f.read()

# Extract coreWritingWords array cleanly
m_core = re.search(r"coreWritingWords:\s*\[(.*?)\]", c1_text, re.S)
core_words = re.findall(r'"([^"]+)"', m_core.group(1))
core_set = set(core_words)

def norm_word(w):
    return re.sub(r"[（(][^）)]*[）)]", "", w).strip()

core_norm = {norm_word(w) for w in core_set}

# Extract supplementalCore entries via regex on lines
m_supp = re.search(r"supplementalCore:\s*\[(.*?)\n  \],", c1_text, re.S)
supp_items = []
for line in m_supp.group(1).splitlines():
    line = line.strip()
    if not line.startswith("{"):
        continue
    # Convert JS object literal keys to JSON keys
    j = re.sub(r'(\bword|\btl|\bzh|\bex|\balt|\bnote):', r'"\1":', line).rstrip(",")
    supp_items.append(json.loads(j))

merged = []
seen = set()

for idx, item in enumerate(supp_items):
    key = (item["word"], item["tl"].split()[0])
    if key in seen:
        continue
    seen.add(key)
    merged.append({
        "id": f"core_{idx+1}",
        "word": item["word"],
        "tl": item["tl"],
        "zh": item["zh"],
        "ex": item["ex"],
        "alt": item["alt"],
        "note": item["note"],
        "isCore": True,
        "hasTrap": bool(item["alt"].strip())
    })

for idx, item in enumerate(raw):
    w = item["word"].strip()
    tl = re.sub(r"\s+", " ", item["tl"]).strip()
    key = (w, tl.split()[0] if tl else "")
    if key in seen:
        continue
    seen.add(key)
    is_core = (w in core_set) or (norm_word(w) in core_norm)
    alt = item["alt"].strip()
    if alt in ("無", "-", "—"):
        alt = ""
    merged.append({
        "id": f"ann_{item['issue']}_{idx+1}",
        "word": w,
        "tl": tl,
        "zh": item["zh"].strip(),
        "ex": item["ex"].strip(),
        "alt": alt,
        "note": item["note"].strip(),
        "isCore": is_core,
        "hasTrap": bool(alt)
    })

merged.sort(key=lambda x: (0 if x["isCore"] else 1, 0 if x["hasTrap"] else 1, x["tl"].lower()))

stats = {
    "total": len(merged),
    "core": sum(1 for x in merged if x["isCore"]),
    "traps": sum(1 for x in merged if x["hasTrap"])
}
print("Merged vocab stats:", stats)

with open(os.path.join(BASE, "vocab_data.json"), "w", encoding="utf-8") as f:
    json.dump(merged, f, ensure_ascii=False)
