"""data/raw/ の AniList データと、下に手で書いたセクションから data/trends.json を作る。

使い方:  python scripts/build_trends.py
  先に  python scripts/fetch_anime.py FALL 2026 / WINTER 2027  を実行しておく。

方針（TRENDS_PLAN.md）
  * 出典URLが確認できたものだけ載せる。順位が分からないものは rank=None（推測で埋めない）
  * items[].id は「見た」の記録キー。作り直しても変わらないように、
    アニメは AniList のローマ字題、それ以外は手で付けたスラッグから作る
  * 同じ作品が複数セクションに出るときは同じ id（例: manga-okaeri-suiheisen）
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
AS_OF = "2026-12-17"

SOURCE_JA = {"MANGA": "マンガ原作", "LIGHT_NOVEL": "ラノベ原作", "NOVEL": "小説原作", "WEB_NOVEL": "Web小説原作",
             "VIDEO_GAME": "ゲーム原作", "ORIGINAL": "オリジナル", "VISUAL_NOVEL": "ノベルゲーム原作",
             "OTHER": "", "MULTIMEDIA_PROJECT": "メディアミックス"}

# ---------------------------------------------------------------------------
# 2026秋アニメ ティア（独断）。ここに無い作品は meanScore 69以上→B、未満→C
# ---------------------------------------------------------------------------
TIER = {
    # SS：スコア・人気・国内の話題がそろって最上位
    195516: "SS",  # 薬屋のひとりごと 第3期
    210482: "SS",  # ジョジョ SBR 2nd&3rd
    195604: "SS",  # ブラッククローバー 第2期
    # S
    195539: "S",   # サイバーパンク エッジランナーズ2
    189123: "S",   # アオのハコ Season2
    213805: "S",   # 氷の城壁 第2期
    213457: "S",   # フールナイト
    191788: "S",   # アオアシ 第2期
    205909: "S",   # ホタルの嫁入り
    # A
    213658: "A",   # ダイヤのA actII
    206814: "A",   # ドラゴンボール超 ビルス
    209872: "A",   # らんま1/2 第3期
    198727: "A",   # 千歳くんはラムネ瓶のなか
    178083: "A",   # 東京リベンジャーズ 三天戦争編
    191656: "A",   # 生徒会にも穴はある！
    212888: "A",   # テムパル
    213657: "A",   # 夜桜さんちの大作戦
    207191: "A",   # 惚れ薬の魔女
    159042: "A",   # 転生したら剣でした 第2期
}
# 一覧から外すもの：パイロット版・ミニ番外編（制作国が日本以外の作品は別途除外）
EXCLUDE = {177636, 220663, 218532, 218938}


def slug(s, n=48):
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return s[:n].rstrip("-")


def anime_id(prefix, m):
    return f"{prefix}-{slug(m['title']['romaji'] or str(m['id']))}"


def official(m):
    for l in m.get("externalLinks") or []:
        if l["site"] == "Official Site" and l["url"].startswith("http"):
            return l["url"]
    return m["siteUrl"]


def anime_meta(m):
    studio = "・".join(s["name"] for s in m["studios"]["nodes"])
    src = SOURCE_JA.get(m.get("source") or "", "")
    return "／".join(x for x in (studio, src) if x)


def fall_tier():
    raw = json.loads((RAW / "anime_2026fall.json").read_text(encoding="utf-8"))
    ms = [m for m in raw["media"] if m["id"] not in EXCLUDE and m.get("countryOfOrigin") == "JP"]
    pop_rank = {m["id"]: i + 1 for i, m in enumerate(sorted(ms, key=lambda m: -(m["popularity"] or 0)))}
    order = {"SS": 0, "S": 1, "A": 2, "B": 3, "C": 4}
    items = []
    for m in ms:
        sc = m["meanScore"]
        tier = TIER.get(m["id"]) or ("B" if (sc or 0) >= 69 else "C")
        items.append({
            "id": anime_id("anime-2026fall", m),
            "title": m["title"]["native"],
            "tier": tier,
            "rank": None,
            "meta": anime_meta(m),
            "comment": f"AniList平均{sc}点・人気{pop_rank[m['id']]}位" if sc else f"AniList人気{pop_rank[m['id']]}位",
            "url": official(m),
            "_k": (order[tier], -(sc or 0), -(m["popularity"] or 0)),
        })
    items.sort(key=lambda x: x.pop("_k"))
    by_title = {m["title"]["native"]: anime_id("anime-2026fall", m) for m in ms}
    return raw["fetched"], items, by_title


def winter_list():
    raw = json.loads((RAW / "anime_2027winter.json").read_text(encoding="utf-8"))
    ms = [m for m in raw["media"] if m.get("countryOfOrigin") == "JP"][:10]
    return raw["fetched"], [{
        "id": anime_id("anime-2027winter", m),
        "title": m["title"]["native"],
        "tier": None, "rank": i + 1,
        "meta": anime_meta(m),
        "comment": "",
        "url": official(m),
    } for i, m in enumerate(ms)]


def items(prefix, rows, ranked=True):
    """rows: (slug, title, meta[, rank]) のタプル"""
    out = []
    for i, r in enumerate(rows):
        s, title, meta = r[0], r[1], r[2]
        rank = r[3] if len(r) > 3 else (i + 1 if ranked else None)
        out.append({"id": f"{prefix}-{s}", "title": title, "tier": None, "rank": rank,
                    "meta": meta, "comment": "", "url": ""})
    return out


def main():
    fall_fetched, tier_items, fall_ids = fall_tier()
    winter_fetched, winter_items = winter_list()

    # 秋アニメ 覇権予想（放送前の読者投票）。ティア表と同じ作品は同じ id にする
    hasha = ["薬屋のひとりごと 第3期", "氷の城壁 第2期", "東京リベンジャーズ 三天戦争編", "アオのハコ Season２",
             "転生貴族、鑑定スキルで成り上がる 第3期", "わたしの幸せな結婚 特別篇", "ホタルの嫁入り",
             "転生したら剣でした 第2期", "夜桜さんちの大作戦 第2期 第2クール", "桃源暗鬼 日光・華厳の滝編"]
    hasha_items = []
    for i, t in enumerate(hasha):
        hasha_items.append({"id": fall_ids.get(t) or "anime-2026fall-watashi-no-shiawase-na-kekkon-tokubetsu",
                            "title": t, "tier": None, "rank": i + 1, "meta": "", "comment": "", "url": ""})

    sections = [
        {
            "id": "anime-2026fall-tier", "category": "anime", "title": "2026秋アニメ ティア表", "kind": "tier",
            "note": "AniListの平均点と人気をもとに、国内の評判で補正した独断ティア。中国配信作・パイロット版は除外。",
            "asOf": fall_fetched,
            "source": {"name": "AniList", "url": "https://anilist.co/search/anime?season=FALL&year=2026"},
            "items": tier_items,
        },
        {
            "id": "anime-2026fall-hasha", "category": "anime", "title": "2026秋アニメ 覇権予想ランキング", "kind": "ranking",
            "note": "放送前に「今期なに観る？」を聞いた読者投票（840票）の男女合計Top10。",
            "asOf": "2026-09-28",
            "source": {"name": "アニメイトタイムズ", "url": "https://www.animatetimes.com/news/details.php?id=1790215357"},
            "items": hasha_items,
        },
        {
            "id": "anime-2027winter-watch", "category": "anime", "title": "2027冬アニメ 注目作", "kind": "ranking",
            "note": "1月開始作のうち、AniListで放送前から注目度（ウォッチ登録数）が高い10本。",
            "asOf": winter_fetched,
            "source": {"name": "AniList", "url": "https://anilist.co/search/anime?season=WINTER&year=2027"},
            "items": winter_items,
        },
        {
            "id": "manga-konomanga2027-otoko", "category": "manga", "title": "このマンガがすごい！2027 オトコ編 Top10",
            "kind": "ranking",
            "note": "公表済みの順位だけ番号付き。残りはTop10入りだが順位不明（全順位はガイドブック本誌）。",
            "asOf": "2026-12-09",
            "source": {"name": "つぶログ（順位）／リアルサウンド（1位）", "url": "https://uniquerui.com/tblog/konomanga-2027/"},
            "items": items("manga", [
                ("999-goushitsu", "999号室", "南賀なん／小学館", 1),
                ("wavers", "ウェイバーズ", "山本和音／KADOKAWA", 3),
                ("maryokugare-no-dark-elf", "魔力枯れのダークエルフ", "板橋大祐／講談社", 6),
                ("okaeri-suiheisen", "おかえり水平線", "渡部大羊／集英社", None),
                ("kanreki-hime", "還暦姫", "奥浩哉／小学館", None),
                ("somewhen-hearts", "さむわんへるつ", "ヤマノエイ／集英社", None),
                ("jikan-chouyaku-tensou-souchi", "時間跳躍式完全無劣化転送装置", "山素／小学館クリエイティブ", None),
                ("susume-shirohana-susumu", "進め！白鼻進", "増村十七／小学館", None),
                ("hitoner", "ヒトナー", "屋宜知宏／集英社", None),
                ("madoi-no-ikimono", "まどいのいきもの ―銀河生物観察記―", "永田礼路／小学館", None),
            ]),
        },
        {
            "id": "manga-konomanga2027-onna", "category": "manga", "title": "このマンガがすごい！2027 オンナ編 Top10",
            "kind": "ranking",
            "note": "公表済みの順位だけ番号付き。残りはTop10入りだが順位不明（全順位はガイドブック本誌）。",
            "asOf": "2026-12-09",
            "source": {"name": "つぶログ（順位）／リアルサウンド（1位）", "url": "https://uniquerui.com/tblog/konomanga-2027/"},
            "items": items("manga", [
                ("talent", "Talent―タレント―", "よしながふみ／集英社", 1),
                ("nora-no-inochi", "ノラのいのち", "胃下舌ミィ／マガジンハウス", 5),
                ("mizu-no-jougi", "水の定規 夕暮宇宙船短編集", "夕暮宇宙船／マガジンハウス", 6),
                ("nihao-oishii-tokyo-biyori", "ニーハオ、おいしい東京日和。", "ZON／リイド社", 10),
                ("aoki-balcanaria", "蒼きバルカナリア", "ささきさ／秋田書店", None),
                ("koi-to-yobu-niwa-sasayaka", "恋と呼ぶにはささやかですが", "萩原ダイスケ／スクウェア・エニックス", None),
                ("sukoshi-nagame-no-isshun", "少し長めの一瞬", "熊倉献／東京創元社", None),
                ("tomodachi-datta-hito", "友達だった人 絹田みや作品集", "絹田みや／光文社", None),
                ("fukushuu-ga-tarinai", "復讐が足りない", "冬野梅子／講談社", None),
                ("horeta-hareta-panda", "惚れたはれたパンダ", "蟹沢ちひろ／講談社", None),
            ]),
        },
        {
            "id": "manga-mangataisho2026", "category": "manga", "title": "マンガ大賞2026", "kind": "ranking",
            "note": "1位が大賞。二次選考ノミネート12作の最終順位。",
            "asOf": "2026-03-26",
            "source": {"name": "KAI-YOU", "url": "https://kai-you.net/article/94991"},
            "items": items("manga", [
                ("hon-nara-uru-hodo", "本なら売るほど", "児島青"),
                ("danmitsu", "「壇蜜」", "清野とおる"),
                ("jashin-no-bentouya-san", "邪神の弁当屋さん", "イシコ"),
                ("okaeri-suiheisen", "おかえり水平線", "渡部大羊"),
                ("tomodachi-datta-hito", "友達だった人 絹田みや作品集", "絹田みや"),
                ("kaijuu-wo-kaibou-suru", "怪獣を解剖する", "サイトウマド"),
                ("robou-no-fujii", "路傍のフジイ", "鍋倉夫"),
                ("thank-you-pitch", "サンキューピッチ", "住吉九"),
                ("riot", "RIOT", "塚田ゆうた"),
                ("mao-no-ichi", "魔男のイチ", "宇佐崎しろ／西修"),
                ("hitokui-mansion", "人喰いマンションと大家のメゾン", "田中空／あきま"),
                ("imouto-wa-shitteiru", "妹は知っている", ""),
            ]),
        },
        {
            "id": "manga-tsugimanga2026-comics", "category": "manga", "title": "次にくるマンガ大賞2026 コミックス部門", "kind": "ranking",
            "note": "ユーザー投票で選ぶ「これから来る」作品。Top5。",
            "asOf": "2026-09-16",
            "source": {"name": "ダ・ヴィンチWeb", "url": "https://ddnavi.com/article/1435137/a/"},
            "items": items("manga", [
                ("somewhen-hearts", "さむわんへるつ", "ヤマノエイ／集英社"),
                ("futari-bus", "ふたりバス", "豊林サカネ／小学館"),
                ("regista", "レジスタ！", "藤丸／小学館"),
                ("parashoppers", "パラショッパーズ", "福地翼／小学館"),
                ("silver-mountain", "シルバーマウンテン", "藤田和日郎／小学館"),
            ]),
        },
        {
            "id": "manga-tsugimanga2026-web", "category": "manga", "title": "次にくるマンガ大賞2026 Webマンガ部門", "kind": "ranking",
            "note": "Top5。",
            "asOf": "2026-09-16",
            "source": {"name": "ダ・ヴィンチWeb", "url": "https://ddnavi.com/article/1435137/a/"},
            "items": items("manga", [
                ("okaeri-suiheisen", "おかえり水平線", "渡部大羊／集英社"),
                ("hitoner", "ヒトナー", "屋宜知宏／集英社"),
                ("haimiya-senpai", "灰宮先輩は怖くてかわいい", "神山すむ／スクウェア・エニックス"),
                ("otona-taisen", "大人大戦", "かっぴー／都築真佐秋／集英社"),
                ("toshidensetsu-senpai", "都市伝説先輩", "平岡一輝／集英社"),
            ]),
        },
        {
            "id": "novel-hontai2026", "category": "novel", "title": "2026年本屋大賞", "kind": "ranking",
            "note": "1位が大賞。ノミネート10作の最終順位。",
            "asOf": "2026-04-09",
            "source": {"name": "本屋大賞 公式", "url": "https://www.hontai.or.jp/history/hontai2026.html"},
            "items": items("novel", [
                ("in-the-megachurch", "イン・ザ・メガチャーチ", "朝井リョウ／日経BP"),
                ("jukushi", "熟柿", "佐藤正午／KADOKAWA"),
                ("prize", "PRIZE―プライズ―", "村山由佳／文藝春秋"),
                ("epicurus-no-shohousen", "エピクロスの処方箋", "夏川草介／水鈴社"),
                ("gyousei", "暁星", "湊かなえ／双葉社"),
                ("koroshiya-no-eigyoujutsu", "殺し屋の営業術", "野宮有／講談社"),
                ("arika", "ありか", "瀬尾まいこ／水鈴社"),
                ("tantei-koishi", "探偵小石は恋しない", "森バジル／小学館"),
                ("ushinawareta-kao", "失われた貌", "櫻田智也／新潮社"),
                ("sayonara-jabberwock", "さよならジャバウォック", "伊坂幸太郎／双葉社"),
            ]),
        },
        {
            "id": "novel-konomys2027", "category": "novel", "title": "このミステリーがすごい！2027年版 国内編", "kind": "ranking",
            "note": "Top10。",
            "asOf": "2026-12-04",
            "source": {"name": "ブックシリーズ", "url": "https://www.bookseries.jp/mystery_novel/amazing-mystery2027"},
            "items": items("novel", [
                ("sekkyuujou-satsujin-jiken", "「石球城」殺人事件", "北山猛邦／講談社"),
                ("eien-no-kioku", "永遠の記憶", "東野圭吾／文藝春秋"),
                ("fire-dome", "ファイアドーム", "辻村深月／小学館"),
                ("gekka-no-ban", "月下の盤", "睦月準也"),
                ("kiryuu-keisatsu-shikkoku-shakai", "機龍警察 漆黒社会", "月村了衛／早川書房"),
                ("zanka", "残火", "辻堂ゆめ"),
                ("tate-to-hoko", "盾と矛", "方丈貴恵／KADOKAWA"),
                ("rakuen", "楽園", "夕木春央／講談社"),
                ("bokura-ga-yuuyami-wo-umeta-basho", "ぼくらが夕闇を埋めた場所", "松樹凛"),
                ("zouhan-yuuri", "造反有理 文革楼の殺人", "稲羽白菟"),
            ]),
        },
        {
            "id": "movie-2026-boxoffice", "category": "movie", "title": "2026年度 国内興行収入 Top10", "kind": "ranking",
            "note": "年度集計（2025年12月〜2026年11月公開作）。数字は公表値、「約」は集計サイトの概算。12月公開のVIVANT等は2027年度扱い。",
            "asOf": "2026-12-01",
            "source": {"name": "シネマデータラボ", "url": "https://cinemadatalab.com/articles/column-2026-boxoffice-ranking-2026-11-14/"},
            "items": items("movie", [
                ("chiikawa-ningyo-no-shima", "映画ちいかわ 人魚の島のひみつ", "192.0億円（11/29時点）"),
                ("zootopia-2", "ズートピア2", "157.1億円"),
                ("conan-highway-no-datenshi", "名探偵コナン ハイウェイの堕天使", "137.0億円"),
                ("toy-story-5", "トイ・ストーリー5", "130.4億円"),
                ("kingdom-tamashii-no-kessen", "キングダム 魂の決戦", "約64億円"),
                ("godzilla-minus-zero-zero", "ゴジラ-0.0", "59.0億円（11/29時点）"),
                ("spider-man-brand-new-day", "スパイダーマン：ブランド・ニュー・デイ", "約58.5億円"),
                ("mama-ga-mou-kono-sekai-ni", "ママがもうこの世界にいなくても 私の命の日記", "44.0億円超"),
                ("odoru-daisousasen-new", "踊る大捜査線 N.E.W.", "35.2億円"),
                ("nanji-hoshi-no-gotoku", "汝、星のごとく", "20億円超"),
            ]),
        },
        {
            "id": "movie-2026h2-picks", "category": "movie", "title": "下半期の話題作", "kind": "list",
            "note": "7〜12月公開作から、アニメ映画中心に。",
            "asOf": "2026-12-14",
            "source": {"name": "映画.com 国内映画ランキング", "url": "https://eiga.com/news/20261207/20/"},
            "items": items("movie", [
                ("chiikawa-ningyo-no-shima", "映画ちいかわ 人魚の島のひみつ", "7/24公開・アニメ"),
                ("toy-story-5", "トイ・ストーリー5", "7月公開・アニメ"),
                ("godzilla-minus-zero-zero", "ゴジラ-0.0", "11/3公開"),
                ("votoms-hexe", "装甲騎兵ボトムズ 灰色の魔女（ヘクセ）", "11月公開・アニメ"),
                ("vivant", "VIVANT", "12/4公開・初週で首位"),
                ("billy-to-mahou-no-hajimari", "ビリーと魔法のはじまり", "12/4公開・ディズニーアニメ"),
                ("kusuriya-boukihi-no-hihou", "劇場版 薬屋のひとりごと 亡妃の秘宝", "12/11公開・アニメ"),
            ], ranked=False),
        },
        {
            "id": "game-tga2026-goty", "category": "game", "title": "The Game Awards 2026 GOTY", "kind": "ranking",
            "note": "12/10（現地）発表。1番が受賞、ほかはノミネート（順不同）。",
            "asOf": "2026-12-10",
            "source": {"name": "Wikipedia（The Game Awards 2026）", "url": "https://en.wikipedia.org/wiki/The_Game_Awards_2026"},
            "items": items("game", [
                ("gta6", "Grand Theft Auto VI", "Rockstar Games／受賞（8部門）", 1),
                ("007-first-light", "007 First Light", "IO Interactive", None),
                ("control-resonant", "Control Resonant", "Remedy Entertainment", None),
                ("zelda-ocarina-of-time", "ゼルダの伝説 時のオカリナ（2026）", "Nintendo", None),
                ("phantom-blade-zero", "Phantom Blade Zero", "S-Game", None),
                ("resident-evil-requiem", "バイオハザード レクイエム", "Capcom", None),
            ]),
        },
    ]

    out = {"asOf": AS_OF, "period": "2026年下半期", "sections": sections}
    (ROOT / "data" / "trends.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    n = sum(len(s["items"]) for s in sections)
    print(f"{len(sections)} sections / {n} items -> data/trends.json")


if __name__ == "__main__":
    main()
