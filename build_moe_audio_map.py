import zipfile, xml.etree.ElementTree as ET, json, re, os, unicodedata
from collections import defaultdict

ODS_PATH = r"C:\Users\User\.gemini\antigravity\scratch\taiyu-c1-mobile\moe_opendata\kautian.ods"
BASE = r"C:\Users\User\.gemini\antigravity\scratch\taiyu-c1-mobile"
T_NS = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
O_NS = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"

def clean_tl(s):
    s = re.sub(r"【[^】]+】", "", str(s or ""))
    s = re.split(r"又音|[/／、]", s)[0]
    s = re.sub(r"[（(][^）)]*[）)]", "", s)
    return s.strip().lower()

def strip_tones(s):
    s = unicodedata.normalize("NFD", clean_tl(s))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")

# 1. Parse all 詞目 rows that have an official audio recording (col 5 non-empty!)
print("Parsing kautian.ods 詞目 audio IDs ...")
by_word = defaultdict(list)   # hz -> [(cid, full_tl, clean_first_tl, all_clean_tls)]
by_exact_tl = {}              # exact lowercase tone-marked tl -> cid (prefer 主詞目)
by_exact_tl_pri = {}

with zipfile.ZipFile(ODS_PATH) as z:
    with z.open("content.xml") as f:
        cur = None
        ridx = 0
        for ev, el in ET.iterparse(f, events=("start", "end")):
            if ev == "start" and el.tag == T_NS + "table":
                cur = el.attrib.get(T_NS + "name", "")
                ridx = 0
            elif ev == "end" and el.tag == T_NS + "table-row":
                if cur == "詞目":
                    row = []
                    for c in el.findall(T_NS + "table-cell"):
                        rep = int(c.attrib.get(T_NS + "number-columns-repeated", 1))
                        if rep > 25: continue
                        txt = "".join(c.itertext()).strip() or c.attrib.get(O_NS + "value", "").strip()
                        row.extend([txt] * rep)
                    if ridx > 0 and len(row) >= 6:
                        cid_str, ctype, hz, tl, audio_fn = row[0], row[1], row[2], row[3], row[5]
                        if cid_str.isdigit() and audio_fn.strip() and tl.strip():
                            cid = int(cid_str)
                            hz_c = re.sub(r"【[^】]+】", "", hz).strip()
                            all_tls = [re.sub(r"【[^】]+】", "", p).strip().lower() for p in re.split(r"[/／]", tl) if p.strip()]
                            first_tl = clean_tl(tl)
                            pri = 2 if ctype == "主詞目" else 1
                            by_word[hz_c].append((cid, pri, first_tl, all_tls))
                            for t in all_tls:
                                if t and (t not in by_exact_tl or pri > by_exact_tl_pri.get(t, 0)):
                                    by_exact_tl[t] = cid
                                    by_exact_tl_pri[t] = pri
                    ridx += 1
                el.clear()

print(f"Indexed {len(by_exact_tl)} exact tone-marked Tâi-lô audio entries from official MOE studio MP3s!")

def match_cid(word, tl_str):
    # 1) Try matching by word + overlapping Tâi-lô
    w_c = re.sub(r"[（(][^）)]*[）)]", "", str(word or "")).strip()
    want_first = clean_tl(tl_str)
    want_base = strip_tones(tl_str)
    cands = by_word.get(w_c, [])
    if cands:
        # Exact tone-marked Tâi-lô match first
        for cid, pri, ftl, atls in sorted(cands, key=lambda x: -x[1]):
            if want_first in atls or want_first == ftl:
                return cid
        # Tone-stripped base match on same word
        for cid, pri, ftl, atls in sorted(cands, key=lambda x: -x[1]):
            if any(strip_tones(t) == want_base for t in atls):
                return cid
    # 2) Exact tone-marked Tâi-lô match globally
    if want_first in by_exact_tl:
        return by_exact_tl[want_first]
    return 0

audio_map = {} # clean lowercase tone-marked tl -> int cid

# 2. Enrich vocab_data.json with `aid` + populate audio_map
vp = os.path.join(BASE, "vocab_data.json")
with open(vp, "r", encoding="utf-8") as f:
    vocab = json.load(f)

v_hit = 0
for item in vocab:
    cid = match_cid(item.get("word", ""), item.get("tl", ""))
    if cid:
        item["aid"] = cid
        k = clean_tl(item.get("tl", ""))
        if k: audio_map[k] = cid
        v_hit += 1
with open(vp, "w", encoding="utf-8") as f:
    json.dump(vocab, f, ensure_ascii=False, separators=(",", ":"))
print(f"VOCAB matched official MOE human MP3: {v_hit} / {len(vocab)} ({v_hit/len(vocab)*100:.1f}%)")

# 3. Map ZH_TAIGI_LOOKUP entries
zp = os.path.join(BASE, "zh_taigi_lookup.js")
with open(zp, "r", encoding="utf-8") as f:
    zraw = f.read()
zdata = json.loads(zraw.split("window.MOE_EXTRA = ", 1)[1].rstrip(";\n "))
z_hit = 0
for item in zdata.get("lookup", []):
    w1 = item["w"].split("/")[0].strip()
    t1 = item["tl"].split("/")[0].strip()
    cid = match_cid(w1, t1)
    if cid:
        k = clean_tl(t1)
        if k: audio_map[k] = cid
        z_hit += 1
print(f"ZH_TAIGI_LOOKUP matched official MOE human MP3: {z_hit} / {len(zdata.get('lookup', []))}")

# 4. Map HANZI_DICT rich single-char readings
hp = os.path.join(BASE, "hanzi_dict.js")
with open(hp, "r", encoding="utf-8") as f:
    hraw = f.read()
hdata = json.loads(hraw.split("window.HANZI_DICT = ", 1)[1].rstrip(";\n "))
h_hit = 0
h_tot = 0
for ch, val in hdata.items():
    if isinstance(val, list):
        for rec in val:
            h_tot += 1
            cid = match_cid(ch, rec[0])
            if cid:
                k = clean_tl(rec[0])
                if k and k not in audio_map:
                    audio_map[k] = cid
                h_hit += 1
print(f"HANZI_DICT single-char readings matched MOE human MP3: {h_hit} / {h_tot}")

# 5. Map all demoTl tokens from c1_content.js, c2_module.js, tailo_basics.js, moe_quiz_bank.js
extra_hits = 0
for fn in ("c1_content.js", "c2_module.js", "tailo_basics.js", "moe_quiz_bank.js"):
    with open(os.path.join(BASE, fn), "r", encoding="utf-8") as f:
        txt = f.read()
    # Extract strings in "tl": "...", "demoTl": "...", "ansTl": "..." AND ["漢字","tailo"] example pairs
    for m in re.finditer(r'(?:"?(?:tl|demoTl|ansTl)"?\s*:\s*)"([^"]+)"', txt):
        raw_val = m.group(1)
        for part in re.split(r"[,，;；]+", raw_val):
            k = clean_tl(part)
            if k and k not in audio_map and k in by_exact_tl:
                audio_map[k] = by_exact_tl[k]
                extra_hits += 1
    for m in re.finditer(r'\[\s*"([^"]+)"\s*,\s*"([^"]+)"\s*\]', txt):
        w_pair, tl_pair = m.group(1), m.group(2)
        k = clean_tl(tl_pair)
        if k and k not in audio_map:
            cid = match_cid(w_pair, tl_pair)
            if cid:
                audio_map[k] = cid
                extra_hits += 1
print(f"Extra C1/C2/TailoBasics/Quiz single-word tokens mapped: {extra_hits}")
print(f"TOTAL entries in MOE_AUDIO_MAP: {len(audio_map)}")

# Spot check 7 tones 東黨棟督同洞毒
for t in ("tong", "tóng", "tòng", "tok", "tông", "tōng", "to̍k", "khì-sin-lóo-miā", "pēnn-īnn", "tsuí", "suí", "gâu"):
    print(f"  check {t} -> cid={audio_map.get(t)}")

out_js = os.path.join(BASE, "moe_audio_map.js")
with open(out_js, "w", encoding="utf-8") as f:
    f.write("window.MOE_AUDIO_MAP = " + json.dumps(audio_map, ensure_ascii=False, separators=(",", ":")) + ";\n")
print(f"Wrote {out_js} ({os.path.getsize(out_js)/1024:.1f} KB)")
