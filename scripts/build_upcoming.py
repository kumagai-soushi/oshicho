"""data/raw/ の AniList データと、下に手で書いたセクションから data/upcoming.json を作る。

使い方:  python scripts/build_upcoming.py
  先に  python scripts/fetch_anime.py WINTER 2027  を実行しておく。
  冬アニメの期待度は data/raw/anime_2027winter_expect.json（AniList id → 本命/注目/ダークホース）。

方針（UPCOMING_PLAN.md）
  * 出典URLが確認できたものだけ載せる。日付が未定なら date=None にして dateLabel に「2027年夏」などと書く
  * 再上映は載せない。アニメかどうか出典で食い違う作品も載せない
  * items[].id は「気になる」の記録キー（want- を前につける）。trends.json と同じ作品は同じ id
"""
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_trends import anime_id, anime_meta, official, slug  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
AS_OF = "2026-12-18"
WD = "月火水木金土日"
EXPECT_ORDER = {"本命": 0, "注目": 1, "ダークホース": 2, "その他": 3}


def label(date, start=False):
    d = dt.date.fromisoformat(date)
    return f"{d.month}/{d.day}({WD[d.weekday()]})" + ("〜" if start else "")


# ---------------------------------------------------------------------------
# 2027冬アニメ 全作品（AniList）＋ 期待度
# ---------------------------------------------------------------------------
def winter_all():
    raw = json.loads((RAW / "anime_2027winter.json").read_text(encoding="utf-8"))
    exp = json.loads((RAW / "anime_2027winter_expect.json").read_text(encoding="utf-8"))
    pop_rank = {m["id"]: i + 1 for i, m in enumerate(sorted(raw["media"], key=lambda m: -(m["popularity"] or 0)))}
    items = []
    for m in raw["media"]:
        e = exp.get(str(m["id"])) or {}
        sd = m["startDate"] or {}
        if sd.get("year") and sd.get("month") and sd.get("day"):
            date = f"{sd['year']:04d}-{sd['month']:02d}-{sd['day']:02d}"
            dlabel = label(date, start=True)
        else:
            date = None
            dlabel = f"{sd['month']}月〜" if sd.get("month") else "2027年冬"
        title = (m["title"]["native"] or m["title"]["romaji"]).replace("\u200b", "").strip()
        meta = anime_meta(m)
        if m.get("countryOfOrigin") == "CN":
            meta = "／".join(x for x in ("中国", meta) if x)
        items.append({
            "id": anime_id("anime-2027winter", m),
            "title": title,
            "expect": e.get("expect", "その他"),
            "date": date,
            "dateLabel": dlabel,
            "meta": meta,
            "comment": e.get("comment") or f"AniList観たい登録 {pop_rank[m['id']]}位",
            "url": official(m),
            "_k": (EXPECT_ORDER[e.get("expect", "その他")], -(m["popularity"] or 0)),
        })
    items.sort(key=lambda x: x.pop("_k"))
    return raw["fetched"], items


# ---------------------------------------------------------------------------
# 手で集めたもの。行 = (slug, title, date or None, dateLabel or None, meta[, url])
#   date があれば dateLabel は自動。trends.json と同じ作品は同じ slug にする
# ---------------------------------------------------------------------------
ANIME_MOVIES = [
    ("cat-in-the-hat", "キャット・イン・ザ・ハット", "2026-12-25", None, "海外／ドクター・スース原作"),
    ("norman-the-snowman", "映画 ノーマン・ザ・スノーマン こどもたちのひとつ星", "2027-01-01", None, "コマ撮りアニメ"),
    ("gundam-seed-freedom-zero", "機動戦士ガンダムSEED FREEDOM ZERO", "2027-01-15", None, "バンダイナムコフィルムワークス・松竹"),
    ("aikatsu-stars-hoshiboshi-no-progress", "アイカツスターズ！ ～星々のProgress～", "2027-01-22", None, ""),
    ("angry-birds-family-mission", "アングリーバード/大奮闘！ファミリー・ミッション", "2027-01-22", None, "海外"),
    ("tamala-2030", "TAMALA 2030 a punk cat in dark", "2027-01-22", None, ""),
    ("pole-princess-croix-du-nord", "ポールプリンセス!! -Croix du Nord-", "2027-01-29", None, ""),
    ("nijigasaki-kanketsuhen-saishuushou", "ラブライブ！虹ヶ咲学園スクールアイドル同好会 完結編 最終章", "2027-02-05", None, "完結編"),
    ("ghost-yoru-no-hate", "ghost/夜の果て", "2027-02-11", None, ""),
    ("labour-keibu-mango-festival", "劇場版ラブールけいぶ 大ピンチ！ねらわれたマンゴーフェスティバル", "2027-02-11", None, "海外（中国）"),
    ("medalist", "劇場版 メダリスト", "2027-02-19", None, "TVアニメの劇場版"),
    ("cyber-formula-asurada", "新世紀GPXサイバーフォーミュラ ASURADA", "2027-02-19", None, ""),
    ("doraemon-jouki-jikansha", "映画ドラえもん のび太の蒸気時間車", "2027-03-05", None, "東宝"),
    ("patlabor-ezy-file-3", "機動警察パトレイバー EZY File 3", "2027-03-05", None, ""),
    ("mizu-no-miyako-no-nero", "水の都のネロ", "2027-03-19", None, "ディズニー＆ピクサー"),
    ("golden-kamuy-bousou-ressha", "ゴールデンカムイ 劇場先行版「暴走列車編」", "2027-03-26", None, "TV最終章の先行上映"),
    ("date-a-live-f-last-date", "デート・ア・ライブF Last Date", "2027-03-26", None, ""),
    ("conan-futari-no-meitantei", "名探偵コナン ふたりの名探偵", "2027-04-16", None, "東宝"),
    ("girls-band-cry-the-movie", "ガールズバンドクライ THE MOVIE", "2027-05-21", None, ""),
    ("cocomelon-the-movie", "ココメロン ザ・ムービー", "2027-05-28", None, "海外"),
    ("spider-verse-beyond", "スパイダーマン：ビヨンド・ザ・スパイダーバース", "2027-06-18", None, "ソニー・ピクチャーズ／日米同時"),
    # 時期未定（月・季節・年まで）
    ("kage-no-jitsuryokusha-zankyou", "劇場版 陰の実力者になりたくて！ 残響編", None, "2027年5月", ""),
    ("one-piece-film-god-valley", "ONE PIECE FILM GOD VALLEY", None, "2027年夏", ""),
    ("shinchan-2027", "映画クレヨンしんちゃん（2027年新作）", None, "2027年夏", ""),
    ("bluey", "映画 ブルーイ", None, "2027年夏", "海外"),
    ("spy-family-2", "劇場版 SPY×FAMILY 第2弾", None, "2027年", ""),
    ("haikyu-vs-chiisana-kyojin", "劇場版ハイキュー!! VS 小さな巨人", None, "2027年", "Production I.G"),
    ("kaiju-8-kanketsuhen", "劇場版 怪獣８号（完結編）", None, "2027年", "Production I.G"),
    ("bocchi-the-rock-hoshi-no-ashiato", "映画ぼっち・ざ・ろっく！ 星のあしあと", None, "2027年", ""),
    ("umi-ga-hashiru-endroll", "海が走るエンドロール", None, "2027年", ""),
    ("code-geass-hoshioi-no-aspal", "コードギアス 星追いのアスパル", None, "2027年", ""),
    ("votoms-hexe-2", "装甲騎兵ボトムズ 灰色の魔女（第2作）", None, "2027年", ""),
    ("pokemon-wildcard", "ポケモン：ワイルドカード", None, "2027年", ""),
    ("ice-age-6", "アイス・エイジ：ぐつぐつロストワールド", None, "2027年", "海外"),
    ("frozen-3", "アナと雪の女王3（仮題）", None, "2027年", "ディズニー／米国 2027-11-24"),
]

LIVE_MOVIES = [
    ("tora-ni-tsubasa", "劇場版 虎に翼", "2027-01-15", None, "東宝／朝ドラの劇場版"),
    ("kaiji-jinsei-revenge-game", "カイジ 人生リベンジゲーム", "2027-01-29", None, "東宝"),
    ("satsujin-no-mon", "殺人の門", "2027-02-19", None, "東宝・KADOKAWA／東野圭吾原作"),
    ("godzilla-x-kong-supernova", "ゴジラxコング スーパーノヴァ", "2027-03-26", None, "東宝／日米同時"),
    ("zelda-live-action", "ゼルダの伝説", "2027-04-30", None, "ソニー・ピクチャーズ／実写／全世界同時"),
    ("star-wars-starfighter", "スター・ウォーズ/スターファイター", "2027-05-28", None, "ウォルト・ディズニー・ジャパン"),
]

SPRING = [  # ciatr の注目度順
    ("kusuriya-no-hitorigoto-3-cour2", "薬屋のひとりごと 第3期 第2クール", None, "2027年4月", "OLM／続編", ""),
    ("kagurabachi", "カグラバチ", None, "2027年4月", "Cypic／新作", "https://anime.kagurabachi.jp/"),
    ("tensura-clayman-revenge", "転生したらスライムだった件 クレイマンREVENGE", None, "2027年4月", "エイトビット／スピンオフ", "https://www.ten-sura.com/"),
    ("boku-no-kokoro-no-yabai-yatsu-3", "僕の心のヤバイやつ 第3期", None, "2027年4月", "シンエイ動画／続編", "https://bokuyaba-anime.com/"),
    ("yuru-camp-season-4", "ゆるキャン△ SEASON４", None, "2027年4月", "フリュー・ピクチャーズ／続編", "https://yurucamp.jp/fourth/"),
    ("skip-to-loafer-2", "スキップとローファー 2nd season", None, "2027年4月", "P.A.WORKS／続編", "https://skip-and-loafer.com/"),
    ("gundam-rg-xarx-zero", "機動戦士ガンダムRG XARX-ZERO", None, "2027年4月", "SOLA ANIMATION／新作", "https://www.gundam-official.com/titles/rg-project/xarx-zero/"),
    ("lona", "LONA", None, "2027年春", "WIT STUDIO／オリジナル（脚本 野木亜紀子）", "https://lona-animation.com/"),
    ("biblia-koshodou", "ビブリア古書堂の事件手帖", None, "2027年4月", "CloverWorks／小説原作", "https://biblia-anime.com/"),
    ("unmei-no-makimodoshi", "運命の巻戻士", None, "2027年4月", "ボンズフィルム／新作", "https://makimodosi.com/"),
]

GAMES = [  # 日付は国内（JST）
    ("persona-4-revival", "ペルソナ4 リバイバル", "2027-02-18", None, "PS5・Xbox・PC（Switch 2版は5/20）"),
    ("fable", "Fable", "2027-02-24", None, "PS5・Xbox・PC"),
    ("ff7-revelation", "ファイナルファンタジーVII リベレーション", "2027-04-08", None, "PS5・Switch 2・Xbox・PC"),
    ("god-of-war-laufey", "ゴッド・オブ・ウォー ラウフェイ", "2027-05-20", None, "PS5（2/16から延期）"),
    ("pokemon-wind-wave", "ポケットモンスター ウインド・ウェーブ", None, "2027年", "Switch 2"),
    ("kingdom-hearts-4", "KINGDOM HEARTS IV", None, "2027年後半", "PS5・Switch 2・Xbox・PC"),
]


def rows(prefix, rs):
    out = []
    for r in rs:
        s, title, date, dlabel, meta = r[:5]
        out.append({"id": f"{prefix}-{s}", "title": title, "expect": None, "date": date,
                    "dateLabel": label(date) if date else dlabel, "meta": meta, "comment": "",
                    "url": r[5] if len(r) > 5 else ""})
    # 日付つき → 日付順、未定は最後（並びは書いた順）
    return sorted(out, key=lambda x: (x["date"] is None, x["date"] or ""))


def main():
    w_fetched, w_items = winter_all()
    sections = [
        {
            "id": "anime-2027winter-all", "category": "anime", "title": "2027冬アニメ 全作品", "kind": "expect",
            "note": "放送前の「観たい」登録数（AniList）を土台に、続編・原作人気・制作会社で補正した独断の期待度。中国配信作も含む。",
            "asOf": w_fetched,
            "source": {"name": "AniList", "url": "https://anilist.co/search/anime?season=WINTER&year=2027"},
            "items": w_items,
        },
        {
            "id": "movie-anime-2027", "category": "movie", "title": "これから公開のアニメ映画", "kind": "schedule",
            "note": "年末〜2027年公開予定の新作（再上映は除く）。日付は複数のまとめで一致したもの。",
            "asOf": "2026-12-17",
            "source": {"name": "アニメイトタイムズ／ciatr／アニメ感想", "url": "https://www.animatetimes.com/tag/details.php?id=4105"},
            "items": rows("movie", ANIME_MOVIES),
        },
        {
            "id": "anime-2027spring-picks", "category": "anime", "title": "2027春アニメ 注目作", "kind": "list",
            "note": "4月開始が発表済みの作品から、ciatrの注目度順に10本。",
            "asOf": "2026-12-17",
            "source": {"name": "ciatr", "url": "https://ciatr.jp/topics/340477"},
            "items": rows("anime-2027spring", SPRING),
        },
        {
            "id": "movie-live-2027", "category": "movie", "title": "2027年 実写映画の期待作", "kind": "schedule",
            "note": "日本公開日が決まっている大作・話題作から6本。",
            "asOf": "2026-12-14",
            "source": {"name": "ciatr", "url": "https://ciatr.jp/topics/340571"},
            "items": rows("movie", LIVE_MOVIES),
        },
        {
            "id": "game-2027-picks", "category": "game", "title": "2027年 発売予定の注目ゲーム", "kind": "schedule",
            "note": "大作として挙げられているもの。発売日は延期されることがある。",
            "asOf": "2026-12-13",
            "source": {"name": "g-scores", "url": "https://g-scores.com/column/big-games-2027/"},
            "items": rows("game", GAMES),
        },
    ]
    out = {"asOf": AS_OF, "period": "2027年の期待作", "sections": sections}
    (ROOT / "data" / "upcoming.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    n = sum(len(s["items"]) for s in sections)
    print(f"{len(sections)} sections / {n} items -> data/upcoming.json")


if __name__ == "__main__":
    main()
