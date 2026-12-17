"""data/trends.json（または data/upcoming.json）の形をチェックする。問題があれば終了コード1。

使い方:  python scripts/validate_trends.py              … trends.json
         python scripts/validate_trends.py upcoming     … upcoming.json
  upcoming では kind（expect/schedule/list）、expect の値、date の形式、dateLabel、
  「want-」をつけても id が100字以内か、も見る
  * 必須項目の抜け・型
  * items[].id の形式（^[a-z0-9-]{1,100}$。DB の seen と同じ制約）
  * 同じ id が別タイトルで使われていないか（同じ作品の共有はOK）
  * 各セクションの出典URLと集計日
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATS = {"anime", "movie", "manga", "novel", "game"}
KINDS = {"tier", "ranking", "list"}
UP_KINDS = {"expect", "schedule", "list"}
EXPECTS = {"本命", "注目", "ダークホース", "その他"}
TIERS = {"SS", "S", "A", "B", "C"}
ID_RE = re.compile(r"^[a-z0-9-]{1,100}$")
URL_RE = re.compile(r"^https?://")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def main():
    up = len(sys.argv) > 1 and sys.argv[1] == "upcoming"
    name = "upcoming.json" if up else "trends.json"
    kinds = UP_KINDS if up else KINDS
    d = json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))
    errs, warns = [], []
    if not DATE_RE.match(d.get("asOf", "")):
        errs.append("asOf がない／日付でない")
    sec_ids, item_titles = set(), {}
    for s in d.get("sections", []):
        sid = s.get("id", "?")
        where = f"[{sid}]"
        if sid in sec_ids:
            errs.append(f"{where} セクションIDが重複")
        sec_ids.add(sid)
        for k in ("id", "category", "title", "kind", "source", "items", "asOf"):
            if k not in s:
                errs.append(f"{where} {k} がない")
        if s.get("category") not in CATS:
            errs.append(f"{where} category が不正: {s.get('category')}")
        if s.get("kind") not in kinds:
            errs.append(f"{where} kind が不正: {s.get('kind')}")
        if not DATE_RE.match(s.get("asOf", "")):
            errs.append(f"{where} asOf（集計日）がない")
        src = s.get("source") or {}
        if not src.get("name") or not URL_RE.match(src.get("url", "")):
            errs.append(f"{where} 出典（name / url）がない")
        if not s.get("items"):
            errs.append(f"{where} items が空")
        for it in s.get("items", []):
            iid = it.get("id", "")
            w = f"{where} {iid or it.get('title')}"
            if not ID_RE.match(iid):
                errs.append(f"{w} id の形式が不正")
            if not it.get("title"):
                errs.append(f"{w} title がない")
            if up:
                if s.get("kind") == "expect" and it.get("expect") not in EXPECTS:
                    errs.append(f"{w} expect が不正: {it.get('expect')}")
                if it.get("date") is not None and not DATE_RE.match(str(it["date"])):
                    errs.append(f"{w} date の形式が不正: {it.get('date')}")
                if not it.get("dateLabel"):
                    errs.append(f"{w} dateLabel がない")
                if len("want-" + iid) > 100:
                    errs.append(f"{w} want- をつけると100字を超える")
            if s.get("kind") == "tier" and it.get("tier") not in TIERS:
                errs.append(f"{w} tier が不正: {it.get('tier')}")
            if it.get("url") and not URL_RE.match(it["url"]):
                errs.append(f"{w} url が http(s) でない")
            if len(it.get("comment") or "") > 40:
                warns.append(f"{w} comment が40字超")
            if iid in item_titles and item_titles[iid] != it.get("title"):
                warns.append(f"{w} 同じidで別タイトル: 「{item_titles[iid]}」/「{it.get('title')}」")
            item_titles.setdefault(iid, it.get("title"))
            if not it.get("url"):
                pass  # 作品URLは任意（出典はセクション単位）
        ids = [it.get("id") for it in s.get("items", [])]
        if len(ids) != len(set(ids)):
            errs.append(f"{where} セクション内でidが重複")
    for w in warns:
        print("注意:", w)
    for e in errs:
        print("エラー:", e)
    n = sum(len(s.get("items", [])) for s in d.get("sections", []))
    print(f"{name}: {len(sec_ids)} sections / {n} items / unique ids {len(item_titles)} — "
          + ("OK" if not errs else f"{len(errs)} errors"))
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
