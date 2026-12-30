import zipfile, xml.etree.ElementTree as ET, json, re, os, random
from collections import Counter, defaultdict

ODS_PATH = r"C:\Users\User\.gemini\antigravity\scratch\taiyu-c1-mobile\moe_opendata\kautian.ods"
BASE = r"C:\Users\User\.gemini\antigravity\scratch\taiyu-c1-mobile"

T_NS = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
O_NS = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"

# Official MOE sub-category -> 8 C-Exam Themes
TOPIC_META = [
    {"id": "emotion", "icon": "🧠", "name": "情緒態度", "desc": "心理狀態、個性風格、待人處事、道德評價"},
    {"id": "society", "icon": "🏛️", "name": "社會法律經濟", "desc": "財務經濟、商業、法律、政治、社會勞動"},
    {"id": "health",  "icon": "🏥", "name": "醫療健康", "desc": "醫療保健、傷疾病痛、生理構造、生養老死"},
    {"id": "edu",     "icon": "📚", "name": "教育語言溝通", "desc": "教育學術、語言文字、交際應酬、科技文學"},
    {"id": "life",    "icon": "🍜", "name": "飲食與生活", "desc": "食物飲料、飲食行為、生活用品、建築交通"},
    {"id": "family",  "icon": "👨‍👩‍👧", "name": "家庭文化禮俗", "desc": "宗族稱謂、婚喪喜慶、戲劇音樂、宗教娛樂"},
    {"id": "nature",  "icon": "🌿", "name": "自然地理時空", "desc": "時間節令、空間方位、自然現象、地理動植物"},
    {"id": "grammar", "icon": "✨", "name": "精準語法修辭", "desc": "性質程度、副詞、量詞、連詞介詞、精準動詞"}
]

CAT_TO_TOPIC = {
    # 1. emotion
    "心理活動": "emotion", "心理狀態": "emotion", "個性風格": "emotion", "氣質態度": "emotion",
    "待人處事": "emotion", "反應、表情": "emotion", "道德評價": "emotion", "才智能力": "emotion",
    "境況、狀態-擬人": "emotion",
    # 2. society
    "財務單位、活動": "society", "錢財資產": "society", "商業": "society", "法律": "society",
    "政治": "society", "國家、社會、民眾": "society", "組織團體": "society", "生活勞動": "society",
    "服務業及其他": "society", "地位、身世、背景": "society", "災禍": "society", "軍事": "society",
    "軍公教業": "society", "農林業": "society", "漁牧業": "society", "生產工具": "society",
    # 3. health
    "醫療保健": "health", "傷疾病痛": "health", "生理構造": "health", "生養老死": "health",
    "體態樣貌": "health", "理容、化妝": "health",
    # 4. edu
    "教育、學術": "edu", "語言、文字、符號": "edu", "交際應酬": "edu", "文學、藝術": "edu",
    "郵電、網路": "edu", "科技、工業": "edu", "文教處所": "edu", "外來詞": "edu",
    # 5. life
    "食物、飲料、煙酒": "life", "飲食行為": "life", "飲食物具": "life", "生活用品": "life",
    "建築物、結構": "life", "衣帽鞋襪": "life", "交通、運輸": "life", "生活狀況": "life",
    "居住環境": "life", "房屋租賃、搬遷": "life", "旅運設施": "life", "道路、橋梁": "life",
    "縫紉洗熨": "life", "旅行": "life", "廢棄物": "life", "珠寶飾品": "life",
    # 6. family
    "宗族、家庭": "family", "稱謂輩分": "family", "性別、婚姻": "family", "婚喪喜慶": "family",
    "戲劇、音樂": "family", "休閒、娛樂": "family", "神明、鬼怪、教派": "family", "廟宇": "family",
    "神職、神巫、信徒": "family", "體育、運動": "family",
    # 7. nature
    "時間節令": "nature", "空間方位": "nature", "自然現象": "nature", "地理": "nature",
    "氣候溫度": "nature", "天文": "nature", "花草樹木": "nature", "蔬果作物": "nature",
    "植物形體、狀態": "nature", "動物形體、行為": "nature", "魚蝦海獸": "nature", "禽類": "nature",
    "獸類": "nature", "昆蟲類": "nature", "河川": "nature", "山脈": "nature", "資源礦物": "nature",
    # 8. grammar
    "性質、程度": "grammar", "副詞": "grammar", "數詞、量詞": "grammar", "連詞、介詞": "grammar",
    "代名詞": "grammar", "助詞、嘆詞": "grammar", "擬聲、擬態": "grammar",
    "一般動詞-行為動詞": "grammar", "一般動詞-靜態動詞": "grammar", "一般動詞-活動動詞": "grammar",
    "感官動作": "grammar", "肢體動作": "grammar", "形貌、體積": "grammar", "顏色、氣味": "grammar",
    "境況、狀態-擬事": "grammar", "境況、狀態-擬物": "grammar"
}

def map_cat_to_topic(cat_str):
    if not cat_str:
        return ""
    # Priority: specific topics before generic grammar
    parts = [p.strip() for p in cat_str.split(",") if p.strip()]
    grammar_fallback = ""
    for p in parts:
        t = CAT_TO_TOPIC.get(p, "")
        if t and t != "grammar":
            return t
        if t == "grammar":
            grammar_fallback = "grammar"
    return grammar_fallback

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

print("Parsing kautian.ods ...")
sheets = parse_ods(ODS_PATH, {"詞目", "義項", "例句", "異用字", "詞彙比較"})

# 1. Index 詞目
entries = {}
word_to_entry = {}
for row in sheets["詞目"][1:]:
    if len(row) < 4: continue
    cid, ctype, hz, tl = row[0], row[1], row[2], row[3]
    cat = row[4] if len(row) > 4 else ""
    hz_clean = re.sub(r"【[^】]+】", "", hz).strip()
    if not cid or not hz_clean or not tl: continue
    if any(ch in hz_clean for ch in ("─", "…", "　")): continue
    e = {
        "id": cid, "type": ctype, "word": hz_clean, "tl": tl.strip(),
        "cat": cat.strip(), "topic": map_cat_to_topic(cat),
        "defs": [], "pos": "", "sents": [], "alts": []
    }
    entries[cid] = e
    if hz_clean not in word_to_entry and ctype == "主詞目":
        word_to_entry[hz_clean] = e

for row in sheets["義項"][1:]:
    if len(row) < 4: continue
    cid, did, pos, gloss = row[0], row[1], row[2], row[3]
    if cid in entries and gloss:
        if not entries[cid]["pos"] and pos:
            entries[cid]["pos"] = pos
        entries[cid]["defs"].append(gloss)

for row in sheets["例句"][1:]:
    if len(row) < 6: continue
    cid, did, seq, s_hz, s_tl, s_zh = row[0], row[1], row[2], row[3], row[4], row[5]
    if cid in entries and s_hz and s_tl and s_zh:
        entries[cid]["sents"].append({"hz": s_hz.strip(), "tl": s_tl.strip(), "zh": s_zh.strip()})

for row in sheets["異用字"][1:]:
    if len(row) < 3: continue
    cid, hz, alt = row[0], row[1], row[2]
    if cid in entries and alt and alt != entries[cid]["word"]:
        if alt not in entries[cid]["alts"]:
            entries[cid]["alts"].append(alt)

# 2. Load existing vocab_data.json and tag EVERY word with its official topic
vocab_path = os.path.join(BASE, "vocab_data.json")
with open(vocab_path, "r", encoding="utf-8") as f:
    vocab = json.load(f)

# Strip any previously supplemented topic-only items if re-running
vocab = [v for v in vocab if not str(v.get("id", "")).startswith("moe_tp_")]

existing_words = set()
topic_counts = Counter()

for item in vocab:
    w_norm = re.sub(r"[（(][^）)]*[）)]", "", item["word"]).strip()
    existing_words.add(item["word"])
    existing_words.add(w_norm)
    e = word_to_entry.get(item["word"]) or word_to_entry.get(w_norm)
    tp = ""
    if e and e["topic"]:
        tp = e["topic"]
    else:
        # Fallback heuristic for core 700-word / PDF items
        zh = (item.get("zh", "") + " " + item.get("note", ""))
        if any(k in zh for k in ("醫", "病", "痛", "藥", "身", "血", "頭", "手", "腳", "眼", "耳", "喘", "暈")): tp = "health"
        elif any(k in zh for k in ("錢", "稅", "法", "政", "商", "工", "社會", "價", "買", "賣", "公司", "官")): tp = "society"
        elif any(k in zh for k in ("吃", "食", "飯", "菜", "茶", "煮", "衣", "屋", "厝", "車", "路", "水", "鞋")): tp = "life"
        elif any(k in zh for k in ("父", "母", "子", "兄", "弟", "姊", "妹", "婚", "嫁", "娶", "家", "神", "廟", "戲")): tp = "family"
        elif any(k in zh for k in ("學", "讀", "寫", "說", "講", "話", "字", "書", "教", "問", "答", "謝")): tp = "edu"
        elif any(k in zh for k in ("天", "日", "月", "年", "時", "風", "雨", "山", "海", "樹", "花", "狗", "魚", "鳥", "地")): tp = "nature"
        elif any(k in zh for k in ("心", "氣", "愛", "恨", "怕", "驚", "怒", "喜", "悲", "煩", "怨", "性", "脾", "人品", "厚", "直")): tp = "emotion"
        else: tp = "grammar"
    item["topic"] = tp
    topic_counts[tp] += 1

print("Initial topic counts among existing 1,124 words:", dict(topic_counts))

# 3. Top up every topic to at least TARGET_PER_TOPIC with rich official entries that have bilingual sentences!
TARGET_PER_TOPIC = 115
random.seed(1160307) # deterministic curation

candidates_by_topic = defaultdict(list)
for e in entries.values():
    if e["type"] != "主詞目": continue
    if not e["topic"]: continue
    w = e["word"]
    if w in existing_words: continue
    if not (2 <= len(w) <= 4): continue
    if not e["defs"] or not e["sents"]: continue
    # Pick best complete sentence
    good_sents = [s for s in e["sents"] if 8 <= len(s["hz"]) <= 40 and w in s["hz"]]
    if not good_sents:
        good_sents = [s for s in e["sents"] if 8 <= len(s["hz"]) <= 40]
    if not good_sents: continue
    best_sent = good_sents[0]
    # Score entry usefulness (prefer entries with variants, crisp glosses, 2-4 chars)
    gloss = e["defs"][0].strip()
    if len(gloss) < 2 or len(gloss) > 85: continue
    score = 0
    if e["alts"]: score += 3
    if len(w) in (2, 3): score += 2
    if len(w) == 4: score += 2
    if w in best_sent["hz"]: score += 2
    if any(p in best_sent["hz"] for p in ("。", "？", "！")): score += 1
    candidates_by_topic[e["topic"]].append((score, e, best_sent, gloss))

added_total = 0
for meta in TOPIC_META:
    tp = meta["id"]
    need = max(0, TARGET_PER_TOPIC - topic_counts[tp])
    if need == 0:
        continue
    pool = candidates_by_topic[tp]
    # Shuffle within same score tier so curation is diverse across sub-categories
    random.shuffle(pool)
    pool.sort(key=lambda x: -x[0])
    picked = 0
    for sc, e, sent, gloss in pool:
        if picked >= need: break
        if e["word"] in existing_words: continue
        existing_words.add(e["word"])
        alt_str = "、".join(e["alts"][:3])
        subcat = e["cat"].split(",")[0].strip()
        is_idiom = (len(e["word"]) == 4 and "仔" not in e["word"] and "的" not in e["word"])
        vocab.append({
            "id": f"moe_tp_{e['id']}",
            "word": e["word"],
            "tl": e["tl"],
            "zh": gloss,
            "ex": "",
            "alt": alt_str,
            "note": f"教育部辭典（{e['pos'] + '・' if e['pos'] else ''}{subcat}）",
            "sent": sent,
            "isCore": False,
            "hasTrap": bool(alt_str),
            "isIdiom": is_idiom,
            "isMoeAdv": True,
            "topic": tp
        })
        picked += 1
        topic_counts[tp] += 1
        added_total += 1

print(f"Added {added_total} topic-pack entries. New total vocab = {len(vocab)}")
print("Final balanced topic counts:", dict(topic_counts))

with open(vocab_path, "w", encoding="utf-8") as f:
    json.dump(vocab, f, ensure_ascii=False, separators=(",", ":"))

# 4. Build 🔍 華語→道地台語速查庫 (ZH_TAIGI_LOOKUP) from official 詞彙比較 + high-value writing pairs
# Group 詞彙比較 by 華語詞目, preferring canonical 通行腔 (from 詞目 match or 高雄混合腔 / 臺南混合腔)
comp_by_zh = defaultdict(lambda: defaultdict(list))
for row in sheets["詞彙比較"][1:]:
    if len(row) < 5: continue
    zh_id, zh_w, accent, tw_hz, tw_tl = row[0].strip(), row[1].strip(), row[2].strip(), row[3].strip(), row[4].strip()
    if not zh_w or not tw_hz or not tw_tl: continue
    # Skip overly weird symbols
    if any(ch in tw_hz for ch in ("─", "…")): continue
    comp_by_zh[zh_w][tw_hz].append((accent, tw_tl))

# Assign a quick-filter tag for writing lookup
def tag_lookup(zh, tw_hz):
    e = word_to_entry.get(tw_hz)
    tp = e["topic"] if e and e["topic"] else ""
    if tp in ("health", "life"): return "life"
    if tp in ("society", "edu"): return "society"
    if tp in ("emotion", "family"): return "emotion"
    if tp in ("grammar", "nature"): return "grammar"
    if any(k in zh for k in ("醫", "病", "痛", "藥", "吃", "喝", "飯", "菜", "衣", "屋", "車", "睡")): return "life"
    if any(k in zh for k in ("錢", "政", "法", "校", "學", "工作", "公司", "會", "社會")): return "society"
    if any(k in zh for k in ("氣", "愛", "怕", "煩", "高興", "生氣", "難過", "人", "家", "爸", "媽")): return "emotion"
    return "grammar"

PREFERRED_ACCENTS = ("高雄混合腔", "臺南混合腔", "臺北偏泉腔", "臺中偏漳腔", "宜蘭偏漳腔")

lookup_map = {}

# Curated C1/C2 high-frequency writing connectors & anti-Mandarin essentials (put first!)
CURATED_WRITING_LOOKUP = [
    ("突然", "雄雄 / 忽然間", "hiông-hiông / hut-jiân-kan", "grammar", "勿直譯「突然」"),
    ("以為", "掠準 / 叫是", "lia̍h-tsún / kiò-sī", "grammar", "比「以為」更道地"),
    ("雖然", "雖然講 / 雖罔", "sui-jiân-kóng / sui-bóng", "grammar", "論說轉折常用"),
    ("但是／不過", "毋過 / 總是", "m̄-koh / tsóng-sī", "grammar", "戒掉「可是/但是」"),
    ("其實", "其實 / 講實在的", "kî-si̍t / kóng si̍t-tsāi--ê", "grammar", "論點切入"),
    ("如果／假如", "若是 / 假使講", "nā-sī / ká-sú kóng", "grammar", "條件假設"),
    ("因為", "因為 / 既然", "in-uī / kì-jiân", "grammar", "因果句"),
    ("所以／因此", "所以 / 按呢生", "sóo-í / án-ne-senn", "grammar", "推論結果"),
    ("而且／並且", "閣再講 / 而且", "koh-tsài kóng / jî-tshiánn", "grammar", "遞進加分"),
    ("不但…而且…", "毋但…閣…", "m̄-nā ... koh ...", "grammar", "C1必備複句"),
    ("不管／無論", "無論 / 毋管", "bô-lūn / m̄-kuán", "grammar", "讓步複句"),
    ("難怪", "莫怪 / 怪無", "bo̍k-kuài / kuài-bô", "grammar", "地道因果轉折"),
    ("幸好／好在", "佳哉 / 好佳哉", "ka-tsài / hó-ka-tsài", "emotion", "口語與敘事極常用"),
    ("竟然／居然", "煞 / 竟然", "suah / kìng-jiân", "grammar", "「煞」超道地！"),
    ("乾脆", "規氣", "kui-khì", "grammar", "勿直譯「乾脆」"),
    ("特地／故意", "刁工 / 故意", "thiau-kang / kòo-ì", "emotion", "推薦用字：刁工"),
    ("原來／本來", "原來 / 本底", "guân-lâi / pún-té", "grammar", "寫作常用"),
    ("慢慢地", "沓沓仔 / 勻勻仔", "ta̍uh-ta̍uh-á / ûn-ûn-á", "grammar", "推薦用字"),
    ("常常／經常", "定定 / 不時", "tiānn-tiānn / put-sî", "grammar", "勿寫「常常」"),
    ("全部／所有", "攏總 / 規个", "lóng-tsóng / kui-ê", "grammar", "勿寫「全部」"),
    ("非常／很", "誠 / 足 / 蓋", "tsiânn / tsiok / kài", "grammar", "比「真」更有層次"),
    ("稍微／一點點", "淡薄仔 / 略略仔", "tām-po̍h-á / lio̍h-lio̍h-á", "grammar", "C2精準程度副詞"),
    ("不一定", "無的確 / 無一定", "bô-tik-khak / bô-it-tīng", "grammar", "論說委婉語氣"),
    ("大概／大約", "大體 / 差不多", "tāi-thé / tsha-put-to", "grammar", "估算用語"),
    ("趕快／連忙", "趕緊 / 緊", "kuánn-kín / kín", "grammar", "勿寫「趕快」"),
    ("剛才／剛剛", "頭拄仔 / 拄才", "thâu-tú-á / tú-tsiah", "grammar", "勿寫「剛才」"),
    ("以後／之後", "了後 / 往後", "liáu-āu / óng-āu", "grammar", "時間連接"),
    ("以前／從前", "進前 / 早前 / 古早", "tsìn-tsîng / tsá-tsîng / kóo-tsá", "grammar", "時間對比"),
    ("現在／目前", "這馬 / 目前", "tsit-má / bo̍k-tsîng", "grammar", "勿寫「現在」"),
    ("最近／近來", "這站仔 / 這陣仔", "tsit-tsām-á / tsit-tsūn-á", "grammar", "推薦用字"),
    ("幫忙／協助", "鬥相共 / 協助", "tàu-sann-kāng / hia̍p-tsōo", "society", "推薦用字：鬥相共"),
    ("照顧／照料", "照顧 / 顧", "tsiàu-kòo / kòo", "health", "長照寫作高頻"),
    ("擔心／煩惱", "煩惱 / 操煩 / 掛慮", "huân-ló / tshau-huân / kuà-lū", "emotion", "C2多樣情緒詞"),
    ("羨慕", "欣羨", "him-siān", "emotion", "推薦用字：欣羨"),
    ("生氣／憤怒", "受氣 / 氣身惱命", "siūnn-khì / khì-sin-lóo-miā", "emotion", "勿寫「生氣」"),
    ("開心／快樂", "歡喜 / 暢快", "huann-hí / thiòng-khuài", "emotion", "勿寫「開心」"),
    ("難過／傷心", "艱苦 / 毋甘 / 鬱卒", "kan-khóo / m̄-kam / ut-tsut", "emotion", "情緒層次"),
    ("麻煩／困擾", "麻煩 / 費氣 / 僫處理", "mâ-huân / huì-khì / oh tshú-lí", "emotion", "推薦用字：僫(難)"),
    ("便宜", "俗", "sio̍k", "society", "勿寫「便宜」"),
    ("昂貴／很貴", "貴森森 / 貴", "kuì-som-som / kuì", "society", "生動形容"),
    ("賺錢／謀生", "趁錢 / 討趁", "thàn-tsînn / thó-thàn", "society", "推薦用字：趁"),
    ("工作／事情", "頭路 / 工課 / 代誌", "thâu-lōo / khang-khuè / tāi-tsì", "society", "區分職業與事務"),
    ("長輩／父母", "序大人 / 長輩", "sī-tuā-lâng / tióng-puè", "family", "推薦用字：序大人"),
    ("晚輩／小孩", "序細 / 囡仔", "sī-sè / gín-á", "family", "勿寫「小孩」"),
    ("大家／各位", "逐家 / 各位", "ta̍k-ke / kok-uī", "edu", "推薦用字：逐家"),
    ("自己", "家己", "ka-kī", "grammar", "勿寫「自己」"),
    ("別人／他人", "別人 / 人", "pa̍t-lâng / lâng", "grammar", "注意讀音 pa̍t-lâng"),
    ("東西／物品", "物件", "mi̍h-kiānn", "life", "勿寫「東西」"),
    ("漂亮／好看", "媠 / 好看", "suí / hó-khuànn", "emotion", "推薦用字：媠"),
    ("厲害／能幹", "𠢕 / 厲害", "gâu / lī-hāi", "emotion", "推薦用字：𠢕"),
    ("聊天／談話", "開講 / 破豆 / 參詳", "khai-káng / phuà-tāu / tsham-siông", "edu", "依正式度選用"),
    ("討論／商量", "討論 / 參詳", "thó-lūn / tsham-siông", "edu", "C卷論說高頻"),
    ("意見／看法", "意見 / 看法 / 觀點", "ì-kiàn / khuànn-huat / kuan-tiám", "edu", "C卷論說高頻"),
    ("影響", "影響", "íng-hióng", "society", "注意聲調 íng-hióng"),
    ("解決／處理", "解決 / 處理 / 排解", "kái-kuat / tshú-lí / pâi-kái", "society", "論說結尾高頻"),
    ("機會", "機會", "ki-huē", "society", "通行腔 ki-huē"),
    ("環境", "環境", "khuân-kíng", "society", "注意是 khuân 非 huân"),
    ("文化傳承", "文化傳承 / 湠根", "bûn-huà thuân-sîng", "edu", "文化題必備"),
    ("母語／台語", "母語 / 臺灣台語", "bó-gí / Tâi-uân Tâi-gí", "edu", "注意 bó-gí / bú-gí"),
    ("健康／養生", "健康 / 勇健", "kiān-khong / ióng-kiānn", "health", "長照題高頻"),
    ("生病", "破病", "phuà-pēnn", "health", "勿直譯「生病」"),
    ("看醫生", "予醫生看 / 看醫生", "hōo i-sing khuànn", "health", "超道地用法！"),
    ("醫院", "病院 / 醫生館", "pēnn-īnn / i-sing-kuán", "health", "辭典標準對照"),
    ("退休", "退休", "thè-hiu", "society", "注意 thè-hiu"),
    ("壓力", "壓力", "ap-li̍k", "emotion", "職場健康題高頻"),
]

for zh, w, tl, cat, tip in CURATED_WRITING_LOOKUP:
    lookup_map[zh] = {"zh": zh, "w": w, "tl": tl, "cat": cat, "tip": tip, "curated": True}

# Now extract from official 詞彙比較 (up to ~700 additional authentic Mandarin -> Taigi pairs!)
comp_ranked = []
for zh_w, hz_dict in comp_by_zh.items():
    if zh_w in lookup_map: continue
    if len(zh_w) < 1 or len(zh_w) > 10: continue
    # Pick the most common Taigi Hanzi across the 10 accents (and prioritize ones that differ from zh_w!)
    ranked_tw = sorted(hz_dict.items(), key=lambda kv: (-len(kv[1]), kv[0] == zh_w))
    top_hz, acc_list = ranked_tw[0]
    # Get canonical 通行腔 pronunciation
    tl_pick = ""
    e_match = word_to_entry.get(top_hz)
    if e_match:
        tl_pick = e_match["tl"].split("/")[0].strip()
    else:
        acc_map = {a: t for a, t in acc_list}
        for pa in PREFERRED_ACCENTS:
            if pa in acc_map:
                tl_pick = acc_map[pa]
                break
        if not tl_pick:
            tl_pick = acc_list[0][1]
    # Optional second common expression
    alt_hz = ""
    if len(ranked_tw) > 1 and len(ranked_tw[1][1]) >= 3 and ranked_tw[1][0] != top_hz:
        alt_hz = ranked_tw[1][0]
    diff_bonus = 10 if top_hz != zh_w else 0
    freq_score = len(acc_list) + diff_bonus
    display_w = f"{top_hz} / {alt_hz}" if alt_hz else top_hz
    cat = tag_lookup(zh_w, top_hz)
    tip = "教育部辭典華台對照（通行腔）"
    comp_ranked.append((freq_score, zh_w, display_w, tl_pick, cat, tip))

comp_ranked.sort(key=lambda x: (-x[0], len(x[1]), x[1]))

# Keep up to 735 official pairs so total is ~800 high-utility entries!
for _, zh_w, display_w, tl_pick, cat, tip in comp_ranked[:735]:
    lookup_map[zh_w] = {"zh": zh_w, "w": display_w, "tl": tl_pick, "cat": cat, "tip": tip, "curated": False}

lookup_list = list(lookup_map.values())
print(f"Generated ZH_TAIGI_LOOKUP with {len(lookup_list)} entries! Breakdown by cat:", Counter(x["cat"] for x in lookup_list))

out_js = os.path.join(BASE, "zh_taigi_lookup.js")
payload = {
    "topics": TOPIC_META,
    "lookup": lookup_list
}
with open(out_js, "w", encoding="utf-8") as f:
    f.write("window.MOE_EXTRA = " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n")

print(f"Wrote {out_js} ({os.path.getsize(out_js)/1024:.1f} KB)")
print(f"Updated {vocab_path} ({os.path.getsize(vocab_path)/1024:.1f} KB)")
