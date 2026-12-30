import zipfile, xml.etree.ElementTree as ET, json, re, os, random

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
                            if rep > 25:
                                continue
                            txt = "".join(c.itertext()).strip()
                            if not txt:
                                txt = c.attrib.get(O_NS + "value", "").strip()
                            row.extend([txt] * rep)
                        if any(row):
                            data[cur].append(row)
                    elem.clear()
    return data

print("Parsing official kautian.ods ...")
sheets = parse_ods(ODS_PATH, {
    "詞目", "義項", "例句", "異用字",
    "義項tuì義項反義", "義項tuì義項近義"
})
for k, v in sheets.items():
    print(f"  {k}: {len(v)} rows (header: {v[0][:6] if v else []})")

# 1. Index 詞目 by id
entries = {}
word_to_entry = {}
for row in sheets["詞目"][1:]:
    if len(row) < 4: continue
    cid, ctype, hz, tl = row[0], row[1], row[2], row[3]
    cat = row[4] if len(row) > 4 else ""
    hz_clean = re.sub(r"【[^】]+】", "", hz).strip()
    if not cid or not hz_clean or not tl:
        continue
    # Skip weird non-word or symbol entries
    if any(ch in hz_clean for ch in ("─", "…", "　")):
        continue
    e = {
        "id": cid, "type": ctype, "word": hz_clean, "tl": tl.strip(),
        "cat": cat.strip(), "defs": [], "pos": "", "sents": [], "alts": []
    }
    entries[cid] = e
    if hz_clean not in word_to_entry and ctype == "主詞目":
        word_to_entry[hz_clean] = e

# 2. Attach 義項
for row in sheets["義項"][1:]:
    if len(row) < 4: continue
    cid, did, pos, gloss = row[0], row[1], row[2], row[3]
    if cid in entries and gloss:
        if not entries[cid]["pos"] and pos:
            entries[cid]["pos"] = pos
        entries[cid]["defs"].append(gloss)

# 3. Attach 例句 (with Hanzi + Tailo + Mandarin!)
for row in sheets["例句"][1:]:
    if len(row) < 6: continue
    cid, did, seq, s_hz, s_tl, s_zh = row[0], row[1], row[2], row[3], row[4], row[5]
    if cid in entries and s_hz and s_tl and s_zh:
        entries[cid]["sents"].append({"hz": s_hz.strip(), "tl": s_tl.strip(), "zh": s_zh.strip()})

# 4. Attach 異用字
for row in sheets["異用字"][1:]:
    if len(row) < 3: continue
    cid, hz, alt = row[0], row[1], row[2]
    if cid in entries and alt and alt != entries[cid]["word"]:
        if alt not in entries[cid]["alts"]:
            entries[cid]["alts"].append(alt)

print("Indexed entries:", len(entries))

# Load existing vocab_data.json so we can enrich existing 480 words with official full bilingual sentences!
with open(os.path.join(BASE, "vocab_data.json"), "r", encoding="utf-8") as f:
    existing_vocab = json.load(f)

existing_words = set()
enriched_cnt = 0
for item in existing_vocab:
    w_norm = re.sub(r"[（(][^）)]*[）)]", "", item["word"]).strip()
    existing_words.add(item["word"])
    existing_words.add(w_norm)
    e = word_to_entry.get(item["word"]) or word_to_entry.get(w_norm)
    if e and e["sents"]:
        # pick best full sentence (length 8..38 chars)
        good_s = [s for s in e["sents"] if 8 <= len(s["hz"]) <= 40 and ("。" in s["hz"] or "？" in s["hz"] or "！" in s["hz"])]
        pick = good_s[0] if good_s else e["sents"][0]
        item["sent"] = pick
        enriched_cnt += 1

print(f"Enriched {enriched_cnt}/{len(existing_vocab)} existing vocab items with official MOE bilingual sentences!")

# 5. Select ~720 NEW high-value C1/C2 vocabulary & idioms from official MOE dictionary
# Priority A: 4-char idioms & proverbs (俗諺 / 四字語) with full definition + bilingual sentence
idioms_pool = []
adv_vocab_pool = []

C1C2_CATS = (
    "語言、溝通", "思想、態度", "心理、情緒", "社會", "人際關係", "交際應酬",
    "行為動作", "性質、程度", "時間、空間", "經濟、商業", "法律、政治", "教育、學習",
    "生活", "健康、醫療", "文化、藝術", "自然"
)

for cid, e in entries.items():
    w = e["word"]
    if w in existing_words or len(w) < 2 or len(w) > 12:
        continue
    if not e["defs"] or not e["sents"]:
        continue
    gloss = e["defs"][0]
    if len(gloss) < 3 or "同「" in gloss or "見「" in gloss:
        continue
    # Choose best full sentence
    full_sents = [s for s in e["sents"] if 10 <= len(s["hz"]) <= 42 and w in s["hz"] and any(p in s["hz"] for p in "。？！")]
    if not full_sents:
        full_sents = [s for s in e["sents"] if 8 <= len(s["hz"]) <= 42 and any(p in s["hz"] for p in "。？！")]
    if not full_sents:
        continue
    sent = full_sents[0]

    # Idiom / Proverb?
    is_idiom = ("俗諺" in e["type"]) or ("諺" in e["pos"]) or (len(w) == 4 and ("形容" in gloss or "比喻" in gloss or "指" in gloss or "表示" in gloss))
    if is_idiom and len(w) <= 10:
        idioms_pool.append((e, gloss, sent))
    elif e["type"] == "主詞目" and 2 <= len(w) <= 4:
        # Prefer entries with rich categories, variants, or clear literary/advanced usage
        score = 0
        if e["alts"]: score += 3
        if len(e["sents"]) >= 2: score += 2
        if any(c in e["cat"] for c in C1C2_CATS): score += 2
        if len(w) >= 3: score += 1
        if score >= 3:
            adv_vocab_pool.append((score, e, gloss, sent))

random.seed(20261228)
random.shuffle(idioms_pool)
# Deduplicate idioms by word
seen_new = set(existing_words)
selected_idioms = []
for e, gloss, sent in idioms_pool:
    if e["word"] in seen_new: continue
    seen_new.add(e["word"])
    selected_idioms.append((e, gloss, sent))
    if len(selected_idioms) >= 220:
        break

adv_vocab_pool.sort(key=lambda x: (-x[0], x[1]["tl"].lower()))
# Mix top scored with shuffled selection for broad topic coverage
top_adv = adv_vocab_pool[:1200]
random.shuffle(top_adv)
selected_adv = []
for sc, e, gloss, sent in top_adv:
    if e["word"] in seen_new: continue
    seen_new.add(e["word"])
    selected_adv.append((e, gloss, sent))
    if len(selected_adv) >= 500:
        break

print(f"Selected NEW official MOE items: {len(selected_idioms)} idioms/proverbs + {len(selected_adv)} C1/C2 vocab = {len(selected_idioms)+len(selected_adv)} new!")

# Append to vocab_data_expanded.json
expanded_vocab = list(existing_vocab)
for e, gloss, sent in selected_idioms:
    expanded_vocab.append({
        "id": f"moe_id_{e['id']}",
        "word": e["word"],
        "tl": e["tl"],
        "zh": gloss[:70] + ("…" if len(gloss) > 70 else ""),
        "ex": "",
        "alt": "、".join(e["alts"][:3]),
        "note": f"教育部辭典分類：{e['cat'] or '俗諺／熟語'}",
        "sent": sent,
        "isCore": False,
        "hasTrap": bool(e["alts"]),
        "isIdiom": True,
        "isMoeAdv": True
    })

for e, gloss, sent in selected_adv:
    expanded_vocab.append({
        "id": f"moe_v_{e['id']}",
        "word": e["word"],
        "tl": e["tl"],
        "zh": gloss[:70] + ("…" if len(gloss) > 70 else ""),
        "ex": "",
        "alt": "、".join(e["alts"][:3]),
        "note": f"教育部辭典（{e['pos'] or '常用詞'}・{e['cat'] or '進階詞彙'}）",
        "sent": sent,
        "isCore": False,
        "hasTrap": bool(e["alts"]),
        "isIdiom": False,
        "isMoeAdv": True
    })

print("Total expanded vocab count:", len(expanded_vocab))

# 6. Build 3 massive official MOE Quiz Banks:
# 6A. 100 Official Example-Sentence Cloze Quizzes (克漏字)
cloze_candidates = []
for e, gloss, sent in selected_adv + selected_idioms:
    w = e["word"]
    if 2 <= len(w) <= 4 and w in sent["hz"] and 12 <= len(sent["hz"]) <= 40:
        # Ensure word appears cleanly once
        if sent["hz"].count(w) == 1:
            cloze_candidates.append((e, gloss, sent))

random.shuffle(cloze_candidates)
# Group distractors by word length + POS for realistic C-exam challenge!
by_len = {}
for e, gloss, sent in cloze_candidates:
    by_len.setdefault(len(e["word"]), []).append(e)

cloze_quizzes = []
for e, gloss, sent in cloze_candidates:
    if len(cloze_quizzes) >= 100: break
    w = e["word"]
    pool = [x for x in by_len.get(len(w), []) if x["word"] != w]
    if len(pool) < 3: continue
    dists = random.sample(pool, 3)
    blanked = sent["hz"].replace(w, "（＿＿）", 1)
    cloze_quizzes.append({
        "q": blanked,
        "zh": sent["zh"],
        "fullHz": sent["hz"],
        "fullTl": sent["tl"],
        "ansWord": w,
        "ansTl": e["tl"],
        "options": [f"{w} ({e['tl']})"] + [f"{d['word']} ({d['tl']})" for d in dists],
        "ans": 0,
        "exp": f"「{w}」({e['tl']})：{gloss[:65]}"
    })

# 6B. 60 Official Synonym / Antonym Quizzes (官方近反義詞)
syn_ant_quizzes = []
# Antonyms (35)
ant_pairs = []
seen_pairs = set()
for row in sheets["義項tuì義項反義"][1:]:
    if len(row) < 6: continue
    w1, g1, w2, g2 = row[1].strip(), row[2].strip(), row[4].strip(), row[5].strip()
    if not (2 <= len(w1) <= 4 and 2 <= len(w2) <= 4): continue
    if w1 == w2 or (w1, w2) in seen_pairs or (w2, w1) in seen_pairs: continue
    e1, e2 = word_to_entry.get(w1), word_to_entry.get(w2)
    if not e1 or not e2: continue
    if len(g1) < 3 or len(g2) < 3: continue
    seen_pairs.add((w1, w2))
    ant_pairs.append((e1, g1, e2, g2))

random.shuffle(ant_pairs)
all_w2_pool = [p[2] for p in ant_pairs[:300]]
for e1, g1, e2, g2 in ant_pairs:
    if len(syn_ant_quizzes) >= 35: break
    dists = [x for x in all_w2_pool if x["word"] not in (e1["word"], e2["word"]) and abs(len(x["word"]) - len(e2["word"])) <= 1]
    if len(dists) < 3: continue
    picks = random.sample(dists, 3)
    syn_ant_quizzes.append({
        "kind": "反義詞",
        "q": f"教育部辭典中，台語「{e1['word']}」（{e1['tl']}｜{g1[:26]}）的【反義詞】是？",
        "options": [f"{e2['word']} ({e2['tl']})"] + [f"{d['word']} ({d['tl']})" for d in picks],
        "ans": 0,
        "demoTl": f"{e1['tl']}, {e2['tl']}",
        "exp": f"「{e1['word']}」({g1[:32]}) ↔ 反義詞為「{e2['word']}」({e2['tl']}｜{g2[:38]})。"
    })

# Synonyms (25)
syn_pairs = []
seen_syn = set()
for row in sheets["義項tuì義項近義"][1:]:
    if len(row) < 6: continue
    w1, g1, w2, g2 = row[1].strip(), row[2].strip(), row[4].strip(), row[5].strip()
    if not (2 <= len(w1) <= 4 and 2 <= len(w2) <= 4): continue
    # Avoid trivial substring overlaps (e.g. 一下 vs 一下仔)
    if w1 in w2 or w2 in w1: continue
    if (w1, w2) in seen_syn or (w2, w1) in seen_syn: continue
    e1, e2 = word_to_entry.get(w1), word_to_entry.get(w2)
    if not e1 or not e2: continue
    if len(g1) < 4 or len(g2) < 4: continue
    seen_syn.add((w1, w2))
    syn_pairs.append((e1, g1, e2, g2))

random.shuffle(syn_pairs)
all_syn_pool = [p[2] for p in syn_pairs[:300]]
for e1, g1, e2, g2 in syn_pairs:
    if len(syn_ant_quizzes) >= 60: break
    dists = [x for x in all_syn_pool if x["word"] not in (e1["word"], e2["word"]) and x["word"] not in e1["word"]]
    if len(dists) < 3: continue
    picks = random.sample(dists, 3)
    syn_ant_quizzes.append({
        "kind": "近義詞",
        "q": f"教育部辭典中，哪一個詞與「{e1['word']}」（{e1['tl']}）意思最接近【近義詞】？",
        "options": [f"{e2['word']} ({e2['tl']})"] + [f"{d['word']} ({d['tl']})" for d in picks],
        "ans": 0,
        "demoTl": f"{e1['tl']}, {e2['tl']}",
        "exp": f"「{e1['word']}」({g1[:30]}) ≈ 近義詞「{e2['word']}」({e2['tl']}｜{g2[:38]})。"
    })

# 6C. 60 Official Idioms / Four-Char Expressions Quizzes (俗諺四字語理解)
idiom_quizzes = []
idiom_clean = [(e, g, s) for e, g, s in selected_idioms if 10 <= len(g) <= 65]
for e, g, s in idiom_clean:
    if len(idiom_quizzes) >= 60: break
    others = [x for x in idiom_clean if x[0]["word"] != e["word"]]
    if len(others) < 3: continue
    dists = random.sample(others, 3)
    idiom_quizzes.append({
        "q": f"台語熟語／俗諺「{e['word']}」（{e['tl']}）的意思是？",
        "options": [g] + [d[1] for d in dists],
        "ans": 0,
        "demoTl": e["tl"],
        "sentHz": s["hz"],
        "sentTl": s["tl"],
        "sentZh": s["zh"],
        "exp": f"例句：{s['hz']}（{s['tl']}｜{s['zh']}）"
    })

print(f"Generated Official MOE Quiz Bank: {len(cloze_quizzes)} cloze + {len(syn_ant_quizzes)} syn/ant + {len(idiom_quizzes)} idioms = {len(cloze_quizzes)+len(syn_ant_quizzes)+len(idiom_quizzes)} quizzes!")

# Write updated vocab_data.json & moe_quiz_bank.js
with open(os.path.join(BASE, "vocab_data.json"), "w", encoding="utf-8") as f:
    json.dump(expanded_vocab, f, ensure_ascii=False)

quiz_bank = {
    "source": "教育部《臺灣台語常用詞辭典》開放資料 (sutian.moe.edu.tw)",
    "cloze": cloze_quizzes,
    "synAnt": syn_ant_quizzes,
    "idioms": idiom_quizzes
}
with open(os.path.join(BASE, "moe_quiz_bank.js"), "w", encoding="utf-8") as f:
    f.write("window.MOE_QUIZ_BANK = " + json.dumps(quiz_bank, ensure_ascii=False) + ";\n")

print("Saved vocab_data.json and moe_quiz_bank.js successfully!")
print("Sample Cloze:", cloze_quizzes[0]["q"], "->", cloze_quizzes[0]["ansWord"])
print("Sample Antonym:", syn_ant_quizzes[0]["q"], "->", syn_ant_quizzes[0]["options"][0])
print("Sample Idiom:", idiom_quizzes[0]["q"], "->", idiom_quizzes[0]["options"][0])
