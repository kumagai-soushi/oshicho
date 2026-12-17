"""AniList から指定クールのアニメ一覧を取得して data/raw/ に保存する。

使い方:  python scripts/fetch_anime.py [SEASON] [YEAR]
  例:    python scripts/fetch_anime.py FALL 2026
標準ライブラリのみ。APIキー不要。
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

API = "https://graphql.anilist.co"
QUERY = """
query ($season: MediaSeason, $year: Int, $page: Int) {
  Page(page: $page, perPage: 50) {
    pageInfo { hasNextPage }
    media(season: $season, seasonYear: $year, type: ANIME,
          format_in: [TV, ONA], isAdult: false, sort: POPULARITY_DESC) {
      id
      title { native romaji english }
      countryOfOrigin
      format
      episodes
      status
      meanScore
      averageScore
      popularity
      favourites
      source
      genres
      startDate { year month day }
      studios(isMain: true) { nodes { name } }
      siteUrl
      externalLinks { site url type }
    }
  }
}
"""


def post(variables):
    body = json.dumps({"query": QUERY, "variables": variables}).encode()
    req = urllib.request.Request(
        API, data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json",
                 "User-Agent": "oshicho-trends/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def main():
    season = (sys.argv[1] if len(sys.argv) > 1 else "FALL").upper()
    year = int(sys.argv[2]) if len(sys.argv) > 2 else 2026
    items, page = [], 1
    while True:
        d = post({"season": season, "year": year, "page": page})
        p = d["data"]["Page"]
        items += p["media"]
        if not p["pageInfo"]["hasNextPage"]:
            break
        page += 1
        time.sleep(1)  # レート制限への配慮
    out = Path(__file__).resolve().parent.parent / "data" / "raw" / f"anime_{year}{season.lower()}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"season": season, "year": year, "fetched": time.strftime("%Y-%m-%d"),
                               "media": items}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(items)} titles -> {out}")


if __name__ == "__main__":
    main()
