import zipfile, xml.etree.ElementTree as ET, json, re, os
from collections import defaultdict

ODS_PATH = r"C:\Users\User\.gemini\antigravity\scratch\taiyu-c1-mobile\moe_opendata\kautian.ods"
BASE = r"C:\Users\User\.gemini\antigravity\scratch\taiyu-c1-mobile"
T_NS = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
O_NS = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"

def first_tl(tl):
    s = re.sub(r"【[^】]+】", "", str(tl or ""))
    s = re.split(r"[/／]", s)[0].strip()
    return s

# 1. Curated high-frequency Mandarin -> Authentic Taiwanese [taigi_hz, tailo] (highest priority!)
# Covers everyday conversation, pronouns, time, conjunctions, verb complements & C1/C2 writing!
CURATED_PHRASES = {
    # Pronouns & people
    "我們": ["咱", "lán"],
    "咱們": ["咱", "lán"],
    "你們": ["恁", "lín"],
    "他們": ["𪜶", "in"],
    "她們": ["𪜶", "in"],
    "它們": ["𪜶", "in"],
    "大家": ["逐家", "ta̍k-ke"],
    "每個人": ["逐个人", "ta̍k ê lâng"],
    "每一個": ["逐个", "ta̍k-ê"],
    "每個": ["逐个", "ta̍k-ê"],
    "自己": ["家己", "ka-kī"],
    "別人": ["別人", "pa̍t-lâng"],
    "其他人": ["別人", "pa̍t-lâng"],
    "小孩子": ["囡仔", "gín-á"],
    "小孩": ["囡仔", "gín-á"],
    "孩子": ["囡仔", "gín-á"],
    "小朋友": ["囡仔", "gín-á"],
    "老人家": ["序大人", "sī-tuā-lâng"],
    "長輩": ["序大人", "sī-tuā-lâng"],
    "父母": ["序大人", "sī-tuā-lâng"],
    "爸爸": ["阿爸", "a-pah"],
    "媽媽": ["阿母", "a-bú"],
    "爺爺": ["阿公", "a-kong"],
    "奶奶": ["阿媽", "a-má"],
    "哥哥": ["阿兄", "a-hiann"],
    "姐姐": ["阿姊", "a-tsí"],
    "姊姊": ["阿姊", "a-tsí"],
    "弟弟": ["小弟", "sió-tī"],
    "妹妹": ["小妹", "sió-muē"],
    "老師": ["先生", "sian-sinn"],
    "醫生": ["醫生", "i-sing"],
    "朋友": ["朋友", "pîng-iú"],
    "老闆": ["頭家", "thâu-ke"],
    "客人": ["人客", "lâng-kheh"],
    "男生": ["查埔人", "tsa-poo-lâng"],
    "女生": ["查某人", "tsa-bóo-lâng"],
    "男人": ["查埔人", "tsa-poo-lâng"],
    "女人": ["查某人", "tsa-bóo-lâng"],
    "兒子": ["後生", "hāu-sinn"],
    "女兒": ["查某囝", "tsa-bóo-kiánn"],
    "先生": ["翁婿", "ang-sài"],
    "老婆": ["某", "bóo"],
    "太太": ["某", "bóo"],

    # Demonstratives & Questions
    "什麼時候": ["啥物時陣", "siánn-mih sî-tsūn"],
    "什麼東西": ["啥物物件", "siánn-mih mi̍h-kiānn"],
    "什麼事": ["啥物代誌", "siánn-mih tāi-tsì"],
    "什麼": ["啥物", "siánn-mih"],
    "為什麼": ["是按怎", "sī-án-tsuánn"],
    "怎麼辦": ["欲按怎", "beh án-tsuánn"],
    "怎麼樣": ["按怎樣", "án-tsuánn-iūnn"],
    "怎麼會": ["哪會", "ná ē"],
    "怎麼": ["按怎", "án-tsuánn"],
    "哪裡": ["佗位", "tó-uī"],
    "哪兒": ["佗位", "tó-uī"],
    "哪一個": ["佗一个", "tó tsi̍t ê"],
    "哪個": ["佗一个", "tó tsi̍t ê"],
    "這裡": ["遮", "tsia"],
    "這邊": ["這爿", "tsit-pîng"],
    "那裡": ["遐", "hia"],
    "那邊": ["彼爿", "hit-pîng"],
    "這件事": ["這件代誌", "tsit kiānn tāi-tsì"],
    "這件事情": ["這件代誌", "tsit kiānn tāi-tsì"],
    "這個": ["這个", "tsit ê"],
    "那個": ["彼个", "hit ê"],
    "這些": ["遮的", "tsia-ê"],
    "那些": ["遐的", "hia-ê"],
    "這樣子": ["按呢生", "án-ne-senn"],
    "這樣": ["按呢", "án-ne"],
    "這麼": ["遮爾", "tsiah-nī"],
    "那麼": ["遐爾", "hiah-nī"],
    "多少錢": ["偌濟錢", "guā-tsē tsînn"],
    "多少": ["偌濟", "guā-tsē"],
    "幾個": ["幾个", "kuí ê"],
    "誰": ["啥人", "siánn-lâng"],

    # Time words
    "今天早上": ["今仔日透早", "kin-á-ji̍t thàu-tsá"],
    "今天晚上": ["今仔暗", "kin-á-àm"],
    "今天": ["今仔日", "kin-á-ji̍t"],
    "明天早上": ["明仔載透早", "bîn-á-tsài thàu-tsá"],
    "明天晚上": ["明仔暗", "bîn-á-àm"],
    "明天": ["明仔載", "bîn-á-tsài"],
    "昨天晚上": ["昨昏暗時", "tsa-hng àm-sî"],
    "昨天": ["昨昏", "tsa-hng"],
    "後天": ["後日", "āu-ji̍t"],
    "前天": ["落昏", "tsoh-ji̍t"],
    "早上": ["透早", "thàu-tsá"],
    "上午": ["頂晡", "tíng-poo"],
    "中午": ["中晝", "tiong-tàu"],
    "下午": ["下晡", "ē-poo"],
    "晚上": ["暗時", "àm-sî"],
    "半夜": ["半暝", "puànn-mê"],
    "現在": ["這馬", "tsit-má"],
    "剛剛": ["頭拄仔", "thâu-tú-á"],
    "剛才": ["頭拄仔", "thâu-tú-á"],
    "等一下": ["等一下", "tán--tsi̍t-ē"],
    "馬上": ["隨", "suî"],
    "立刻": ["隨", "suî"],
    "趕快": ["趕緊", "kuánn-kín"],
    "最近": ["這站仔", "tsit-tsām-á"],
    "以後": ["了後", "liáu-āu"],
    "之後": ["了後", "liáu-āu"],
    "以前": ["進前", "tsìn-tsîng"],
    "之前": ["進前", "tsìn-tsîng"],
    "從前": ["古早", "kóo-tsá"],
    "時候": ["時陣", "sî-tsūn"],
    "每天": ["逐工", "ta̍k-kang"],
    "天天": ["逐工", "ta̍k-kang"],
    "常常": ["定定", "tiānn-tiānn"],
    "經常": ["定定", "tiānn-tiānn"],
    "有時候": ["有時陣", "ū-sî-tsūn"],
    "一直": ["一直", "it-ti̍t"],
    "今年": ["今年", "kin-nî"],
    "明年": ["明年", "mê-nî"],
    "去年": ["舊年", "kū-nî"],
    "週末": ["拜六禮拜", "pài-la̍k lé-pài"],
    "星期天": ["禮拜日", "lé-pài-ji̍t"],

    # Conjunctions, Adverbs & Modals (C1/C2 gold!)
    "有沒有": ["敢有", "kám ū"],
    "是不是": ["敢是", "kám sī"],
    "會不會": ["敢會", "kám ē"],
    "能不能": ["敢會當", "kám ē-tàng"],
    "可不可以": ["敢會當", "kám ē-tàng"],
    "要不要": ["欲抑毋", "beh ia̍h m̄"],
    "可以": ["會當", "ē-tàng"],
    "不可以": ["袂使", "bē-sái"],
    "不能": ["袂當", "bē-tàng"],
    "應該": ["應該", "ing-kai"],
    "必須": ["著愛", "tio̍h-ài"],
    "一定要": ["一定愛", "it-tīng ài"],
    "想要": ["想欲", "siūnn-beh"],
    "希望": ["希望", "hi-bāng"],
    "不要": ["莫", "mài"],
    "不用": ["免", "bián"],
    "不必": ["免", "bián"],
    "還沒": ["猶未", "iáu-buē"],
    "還沒有": ["猶未", "iáu-buē"],
    "沒有": ["無", "bô"],
    "不是": ["毋是", "m̄-sī"],
    "不會": ["袂", "bē"],
    "不敢": ["毋敢", "m̄-kánn"],
    "不想": ["無想欲", "bô siūnn-beh"],
    "不願意": ["毋願", "m̄-guān"],
    "但是": ["毋過", "m̄-koh"],
    "可是": ["毋過", "m̄-koh"],
    "不過": ["毋過", "m̄-koh"],
    "雖然": ["雖然", "sui-jiân"],
    "因為": ["因為", "in-uī"],
    "所以": ["所以", "sóo-í"],
    "如果": ["若是", "nā-sī"],
    "假如": ["假使講", "ká-sú kóng"],
    "還是": ["抑是", "ia̍h-sī"],
    "或者": ["抑是", "ia̍h-sī"],
    "或是": ["抑是", "ia̍h-sī"],
    "而且": ["而且", "jî-tshiánn"],
    "並且": ["閣再講", "koh-tsài kóng"],
    "不但": ["毋但", "m̄-nā"],
    "而且": ["而且", "jî-tshiánn"],
    "不管": ["無論", "bô-lūn"],
    "無論": ["無論", "bô-lūn"],
    "其實": ["其實", "kî-si̍t"],
    "原來": ["原來", "guân-lâi"],
    "突然": ["雄雄", "hiông-hiông"],
    "忽然": ["雄雄", "hiông-hiông"],
    "以為": ["掠準", "lia̍h-tsún"],
    "幸好": ["佳哉", "ka-tsài"],
    "好在": ["好佳哉", "hó-ka-tsài"],
    "難怪": ["莫怪", "bo̍k-kuài"],
    "竟然": ["煞", "suah"],
    "居然": ["煞", "suah"],
    "乾脆": ["規氣", "kui-khì"],
    "故意": ["刁工", "thiau-kang"],
    "特地": ["刁工", "thiau-kang"],
    "非常": ["真", "tsin"],
    "很": ["真", "tsin"],
    "太": ["傷", "siunn"],
    "比較": ["較", "khah"],
    "最": ["上", "siōng"],
    "全部": ["攏總", "lóng-tsóng"],
    "都": ["攏", "lóng"],
    "一起": ["做伙", "tsò-hué"],
    "慢慢地": ["沓沓仔", "ta̍uh-ta̍uh-á"],
    "慢慢": ["沓沓仔", "ta̍uh-ta̍uh-á"],
    "稍微": ["淡薄仔", "tām-po̍h-á"],
    "一點點": ["淡薄仔", "tām-po̍h-á"],
    "大概": ["大體", "tāi-thé"],
    "差不多": ["差不多", "tsha-put-to"],
    "不一定": ["無的確", "bô-tik-khak"],
    "真的": ["真正", "tsin-tsiànn"],
    "正在": ["咧", "teh"],
    "已經": ["已經", "í-king"],
    "還要": ["閣愛", "koh ài"],
    "還有": ["閣有", "koh ū"],
    "也有": ["嘛有", "mā ū"],
    "也是": ["嘛是", "mā sī"],
    "也會": ["嘛會", "mā ē"],
    "也好": ["嘛好", "mā hó"],

    # High-frequency everyday & C1/C2 Verbs & Complements
    "吃不下": ["食袂落", "tsia̍h bē lo̍h"],
    "吃飽了嗎": ["食飽未", "tsia̍h-pá--buē"],
    "吃飽了": ["食飽矣", "tsia̍h-pá--ah"],
    "吃飽": ["食飽", "tsia̍h-pá"],
    "吃飯": ["食飯", "tsia̍h-pn̄g"],
    "吃東西": ["食物件", "tsia̍h mi̍h-kiānn"],
    "吃早餐": ["食早頓", "tsia̍h tsá-tǹg"],
    "吃午餐": ["食中晝", "tsia̍h tiong-tàu"],
    "吃晚餐": ["食暗頓", "tsia̍h àm-tǹg"],
    "吃藥": ["食藥仔", "tsia̍h io̍h-á"],
    "喝茶": ["啉茶", "lim-tê"],
    "喝水": ["啉水", "lim-tsuí"],
    "喝咖啡": ["啉咖啡", "lim ka-pi"],
    "喝酒": ["啉酒", "lim-tsiú"],
    "看醫生": ["予醫生看", "hōo i-sing khuànn"],
    "看不懂": ["看無", "khuànn bô"],
    "看得懂": ["看有", "khuànn ū"],
    "看見": ["看著", "khuànn--tio̍h"],
    "看到": ["看著", "khuànn--tio̍h"],
    "看看": ["看覓", "khuànn-māi"],
    "聽不懂": ["聽無", "thiann bô"],
    "聽得懂": ["聽有", "thiann ū"],
    "聽說": ["聽講", "thiann-kóng"],
    "聽到": ["聽著", "thiann--tio̍h"],
    "不知道": ["毋知影", "m̄ tsai-iánn"],
    "知道": ["知影", "tsai-iánn"],
    "忘記": ["袂記得", "buē-kì-tit"],
    "記得": ["會記得", "ē-kì-tit"],
    "來不及": ["袂赴", "buē-hù"],
    "來得及": ["會赴", "ē-hù"],
    "找不到": ["揣無", "tshuē bô"],
    "找到": ["揣著", "tshuē--tio̍h"],
    "買不到": ["買無", "bué bô"],
    "睡不著": ["睏袂去", "khùn bē khì"],
    "睡覺": ["睏", "khùn"],
    "起床": ["起床", "khí-tshn̂g"],
    "回家": ["轉去", "tńg--khì"],
    "回來": ["轉來", "tńg--lâi"],
    "回去": ["轉去", "tńg--khì"],
    "出門": ["出門", "tshut-mn̂g"],
    "出去": ["出去", "tshut--khì"],
    "進來": ["入來", "ji̍p--lâi"],
    "進去": ["入去", "ji̍p--khì"],
    "下雨": ["落雨", "lo̍h-hōo"],
    "說話": ["講話", "kóng-uē"],
    "聊天": ["開講", "khai-káng"],
    "討論": ["討論", "thó-lūn"],
    "商量": ["參詳", "tsham-siông"],
    "讀書": ["讀冊", "tha̍k-tsheh"],
    "看書": ["看冊", "khuànn-tsheh"],
    "寫字": ["寫字", "siá-jī"],
    "學習": ["學習", "ha̍k-si̍p"],
    "練習": ["練習", "liān-si̍p"],
    "考試": ["考試", "khó-tshì"],
    "檢定": ["檢定", "kiám-tīng"],
    "通過": ["通過", "thong-kuè"],
    "幫忙": ["鬥相共", "tàu-sann-kāng"],
    "幫助": ["鬥相共", "tàu-sann-kāng"],
    "幫我": ["共我鬥相共", "kā guá tàu-sann-kāng"],
    "照顧": ["照顧", "tsiàu-kòo"],
    "休息": ["歇睏", "hioh-khùn"],
    "工作": ["做工課", "tsò khang-khuè"],
    "上班": ["上班", "siōng-pan"],
    "下班": ["下班", "hā-pan"],
    "賺錢": ["趁錢", "thàn-tsînn"],
    "花錢": ["開錢", "khai-tsînn"],
    "買東西": ["買物件", "bué mi̍h-kiānn"],
    "生病": ["破病", "phuà-pēnn"],
    "感冒": ["寒著", "kuânn--tio̍h"],
    "發燒": ["發燒", "huat-sio"],
    "頭痛": ["頭殼痛", "thâu-khak thiànn"],
    "肚子痛": ["腹肚痛", "pak-tóo thiànn"],
    "喜歡": ["佮意", "kah-ì"],
    "討厭": ["厭氣", "iàn-khì"],
    "開心": ["歡喜", "huann-hí"],
    "高興": ["歡喜", "huann-hí"],
    "快樂": ["快樂", "khuài-lo̍k"],
    "生氣": ["受氣", "siūnn-khì"],
    "難過": ["艱苦", "kan-khóo"],
    "傷心": ["傷心", "siong-sim"],
    "擔心": ["煩惱", "huân-ló"],
    "煩惱": ["煩惱", "huân-ló"],
    "羨慕": ["欣羨", "him-siān"],
    "害怕": ["驚", "kiann"],
    "擔心": ["煩惱", "huân-ló"],
    "不好意思": ["歹勢", "pháinn-sè"],
    "對不起": ["歹勢", "pháinn-sè"],
    "謝謝": ["多謝", "to-siā"],
    "感謝": ["感謝", "kám-siā"],
    "沒關係": ["無要緊", "bô-iàu-kín"],
    "不要緊": ["無要緊", "bô-iàu-kín"],
    "再見": ["再會", "tsài-huē"],
    "你好嗎": ["你好無", "lí hó--bô"],
    "你好": ["你好", "lí hó"],
    "早安": ["𠢕早", "gâu-tsá"],
    "晚安": ["暗安", "àm-an"],

    # Adjectives & Nouns
    "好吃": ["好食", "hó-tsia̍h"],
    "難吃": ["歹食", "pháinn-tsia̍h"],
    "好看": ["好看", "hó-khuànn"],
    "漂亮": ["媠", "suí"],
    "美麗": ["媠", "suí"],
    "帥氣": ["緣投", "iân-tâu"],
    "厲害": ["𠢕", "gâu"],
    "聰明": ["巧", "khiáu"],
    "可愛": ["古錐", "kóo-tsui"],
    "便宜": ["俗", "sio̍k"],
    "麻煩": ["麻煩", "mâ-huân"],
    "困難": ["困難", "khùn-lân"],
    "很難": ["真僫", "tsin oh"],
    "容易": ["簡單", "kán-tan"],
    "重要": ["重要", "tiōng-iàu"],
    "特別": ["特別", "ti̍k-pia̍t"],
    "辛苦": ["辛苦", "sin-khóo"],
    "舒服": ["爽快", "sóng-khuài"],
    "不舒服": ["無爽快", "bô sóng-khuài"],
    "醫院": ["病院", "pēnn-īnn"],
    "東西": ["物件", "mi̍h-kiānn"],
    "事情": ["代誌", "tāi-tsì"],
    "衣服": ["衫仔褲", "sann-á-khòo"],
    "鞋子": ["鞋仔", "ê-á"],
    "房子": ["厝", "tshù"],
    "家裡": ["厝內", "tshù-lāi"],
    "在家": ["佇厝", "tī tshù"],
    "天氣": ["天氣", "thinn-khì"],
    "太陽": ["日頭", "ji̍t-thâu"],
    "月亮": ["月娘", "gue̍h-niû"],
    "台灣台語": ["臺灣台語", "Tâi-uân Tâi-gí"],
    "臺灣台語": ["臺灣台語", "Tâi-uân Tâi-gí"],
    "台灣話": ["臺灣話", "Tâi-uân-uē"],
    "台語": ["台語", "Tâi-gí"],
    "臺語": ["臺語", "Tâi-gí"],
    "台灣": ["臺灣", "Tâi-uân"],
    "臺灣": ["臺灣", "Tâi-uân"],
    "台羅": ["臺羅", "Tâi-lô"],
    "臺羅": ["臺羅", "Tâi-lô"],
    "拼音": ["拼音", "phing-im"],
    "漢字": ["漢字", "Hàn-jī"],
    "句子": ["句子", "kù-tsú"],
    "翻譯": ["翻譯", "huan-i̍k"],

    # Single-char high-frequency Mandarin -> Taigi grammar/lexical swaps
    "他": ["伊", "i"],
    "她": ["伊", "i"],
    "它": ["伊", "i"],
    "我": ["我", "guá"],
    "你": ["你", "lí"],
    "妳": ["你", "lí"],
    "的": ["的", "ê"],
    "在": ["佇", "tī"],
    "給": ["予", "hōo"],
    "被": ["予", "hōo"],
    "把": ["共", "kā"],
    "跟": ["佮", "kah"],
    "和": ["佮", "kah"],
    "吃": ["食", "tsia̍h"],
    "喝": ["啉", "lim"],
    "說": ["講", "kóng"],
    "看": ["看", "khuànn"],
    "聽": ["聽", "thiann"],
    "想": ["想", "siūnn"],
    "要": ["欲", "beh"],
    "去": ["去", "khì"],
    "來": ["來", "lâi"],
    "做": ["做", "tsò"],
    "找": ["揣", "tshuē"],
    "買": ["買", "bué"],
    "賣": ["賣", "buē"],
    "走": ["行", "kiânn"],
    "跑": ["走", "tsáu"],
    "站": ["徛", "khiā"],
    "坐": ["坐", "tsē"],
    "睡": ["睏", "khùn"],
    "穿": ["穿", "tshīng"],
    "拿": ["提", "the̍h"],
    "別": ["莫", "mài"],
    "沒": ["無", "bô"],
    "不": ["毋", "m̄"],
    "是": ["是", "sī"],
    "有": ["有", "ū"],
    "也": ["嘛", "mā"],
    "又": ["閣", "koh"],
    "再": ["閣", "koh"],
    "還": ["猶", "iáu"],
    "就": ["就", "tō"],
    "才": ["才", "tsiah"],
    "這": ["這", "tsit"],
    "那": ["彼", "hit"],
    "個": ["个", "ê"],
    "多": ["濟", "tsē"],
    "少": ["少", "tsió"],
    "好": ["好", "hó"],
    "壞": ["歹", "pháinn"],
    "貴": ["貴", "kuì"],
    "快": ["緊", "kín"],
    "慢": ["慢", "bān"],
    "大": ["大", "tuā"],
    "小": ["細", "sè"],
    "高": ["懸", "kuân"],
    "低": ["低", "kē"],
    "冷": ["寒", "kuânn"],
    "熱": ["熱", "jua̍h"],
    "痛": ["痛", "thiànn"],
    "家": ["厝", "tshù"],
    "錢": ["錢", "tsînn"],
    "水": ["水", "tsuí"],
    "飯": ["飯", "pn̄g"],
    "菜": ["菜", "tshài"],
    "肉": ["肉", "bah"],
    "魚": ["魚", "hî"],
    "茶": ["茶", "tê"],
    "書": ["冊", "tsheh"],
    "字": ["字", "jī"],
    "話": ["話", "uē"],
    "路": ["路", "lōo"],
    "車": ["車", "tshia"],
    "雨": ["雨", "hōo"],
    "風": ["風", "hong"],
    "人": ["人", "lâng"],
    "天": ["天", "thinn"],
    "年": ["年", "nî"],
    "月": ["月", "gue̍h"],
    "日": ["日", "ji̍t"],
}

# 2. Parse kautian.ods to add official 詞彙比較 + high-frequency 2~4 char 詞目 (so multi-char Chinese compounds get EXACT hyphenated MOE Tâi-lô!)
def parse_ods(path, target_sheets):
    data = {s: [] for s in target_sheets}
    with zipfile.ZipFile(path) as z:
        with z.open("content.xml") as f:
            cur = None; keep = False
            for ev, el in ET.iterparse(f, events=("start", "end")):
                if ev == "start" and el.tag == T_NS + "table":
                    cur = el.attrib.get(T_NS + "name", "")
                    keep = cur in target_sheets
                elif ev == "end" and el.tag == T_NS + "table-row":
                    if keep:
                        row = []
                        for c in el.findall(T_NS + "table-cell"):
                            rep = int(c.attrib.get(T_NS + "number-columns-repeated", 1))
                            if rep > 25: continue
                            txt = "".join(c.itertext()).strip() or c.attrib.get(O_NS + "value", "").strip()
                            row.extend([txt] * rep)
                        if any(row):
                            data[cur].append(row)
                    el.clear()
    return data

print("Parsing kautian.ods for Mandarin->Taigi sentence dictionary ...")
sheets = parse_ods(ODS_PATH, {"詞目", "詞彙比較"})

# Build word -> canonical first_tl from 詞目 (主詞目 + 臺華共同詞)
subak_tl = {}
subak_2to4 = {}
shared_idioms_4 = {}
for row in sheets["詞目"][1:]:
    if len(row) < 4: continue
    ctype, hz, tl = row[1], row[2], row[3]
    hz_c = re.sub(r"【[^】]+】", "", hz).strip()
    if not hz_c or not tl or any(ch in hz_c for ch in ("─", "…", "　", "（", "(")):
        continue
    ftl = first_tl(tl)
    if not ftl: continue
    if ctype in ("主詞目", "臺華共同詞"):
        if hz_c not in subak_tl:
            subak_tl[hz_c] = ftl
        if 2 <= len(hz_c) <= 4 and hz_c not in subak_2to4:
            subak_2to4[hz_c] = ftl
        if len(hz_c) == 4 and all("\u4e00" <= c <= "\u9fff" for c in hz_c):
            if not any(c in hz_c for c in "仔咧甲毋啥佗佇予佮袂𠢕媠跤揣"):
                if hz_c not in shared_idioms_4:
                    shared_idioms_4[hz_c] = ftl

# Merge 詞彙比較 (Mandarin -> Taigi Hanzi + canonical 通行腔 Tâi-lô)
comp_by_zh = defaultdict(lambda: defaultdict(list))
for row in sheets["詞彙比較"][1:]:
    if len(row) < 5: continue
    zh_w, accent, tw_hz, tw_tl = row[1].strip(), row[2].strip(), row[3].strip(), row[4].strip()
    if not zh_w or not tw_hz or not tw_tl or any(ch in tw_hz for ch in ("─", "…")):
        continue
    # Only clean 2..6 char Mandarin phrases without punctuation
    if 2 <= len(zh_w) <= 6 and not any(p in zh_w for p in ("、", "，", "（", "(", "/")):
        comp_by_zh[zh_w][tw_hz].append((accent, tw_tl))

dict_map = dict(CURATED_PHRASES)

PREF_ACC = ("高雄混合腔", "臺南混合腔", "臺北偏泉腔", "臺中偏漳腔", "宜蘭偏漳腔")
comp_added = 0
for zh_w, hz_dict in comp_by_zh.items():
    if zh_w in dict_map: continue
    ranked = sorted(hz_dict.items(), key=lambda kv: (-len(kv[1]), kv[0] == zh_w))
    top_hz, acc_list = ranked[0]
    tl_pick = subak_tl.get(top_hz, "")
    if not tl_pick:
        amap = {a: t for a, t in acc_list}
        for pa in PREF_ACC:
            if pa in amap:
                tl_pick = amap[pa]
                break
        if not tl_pick:
            tl_pick = acc_list[0][1]
    dict_map[zh_w] = [top_hz, first_tl(tl_pick)]
    comp_added += 1

# Also add common 2-char and 3-char shared-Hanzi Mandarin/Taiwanese compounds from 詞目 (e.g. 政府, 環境, 社會, 問題, 健康, 機會, 經驗...)
# Filter out dialect-specific rare characters so we keep clean ~2,500 most-used shared compounds!
COMMON_SURPLUS_ADDED = 0
# Prioritize words that appear in our 1,196 VOCAB or are clean 2-char standard CJK compounds
with open(os.path.join(BASE, "vocab_data.json"), "r", encoding="utf-8") as f:
    vocab_items = json.load(f)
for v in vocab_items:
    w = re.sub(r"[（(][^）)]*[）)]", "", v["word"]).strip()
    if 2 <= len(w) <= 4 and w not in dict_map:
        dict_map[w] = [w, first_tl(v["tl"])]
        COMMON_SURPLUS_ADDED += 1

# Add all official MOE 4-char 主詞目 + 臺華共同詞 (proper official MOE Tâi-lô, never broken into colloquial chars!)
shared4_added = 0
for w, tl in shared_idioms_4.items():
    if w not in dict_map:
        dict_map[w] = [w, tl]
        shared4_added += 1

# Add all 2-char standard BMP CJK compounds from 詞目 (limit to clean everyday 2-char words ~4,500)
extra_2char = 0
for w, tl in subak_2to4.items():
    if len(w) == 2 and w not in dict_map and all("\u4e00" <= c <= "\u9fff" for c in w):
        # Skip ones containing dialect-only function chars like 仔/咧/甲/毋/啥/佗/佇/予/佮/袂
        if any(c in w for c in "仔咧甲毋啥佗佇予佮袂𠢕媠跤揣"):
            continue
        dict_map[w] = [w, tl]
        extra_2char += 1
        if extra_2char >= 4500:
            break

# Compact encoding: if zh == tw_hz, store bare string "tailo" (saves 40% space!); if zh != tw_hz, store ["tw_hz", "tailo"]
compact = {}
for k, pair in dict_map.items():
    if pair[0] == k:
        compact[k] = pair[1]
    else:
        compact[k] = pair

out_path = os.path.join(BASE, "zh2taigi_dict.js")
with open(out_path, "w", encoding="utf-8") as f:
    f.write("window.ZH2TAIGI_DICT = " + json.dumps(compact, ensure_ascii=False, separators=(",", ":")) + ";\n")

print(f"Compiled ZH2TAIGI_DICT: curated={len(CURATED_PHRASES)}, comp={comp_added}, vocab={COMMON_SURPLUS_ADDED}, moe4char={shared4_added}, shared2char={extra_2char} => TOTAL={len(compact)} entries!")
print(f"Wrote {out_path} ({os.path.getsize(out_path)/1024:.1f} KB)")
