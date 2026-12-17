# oshicho
サブカル会推し帳Git

## トレンドタブ（data/trends.json）

設計は `TRENDS_PLAN.md`。データは静的JSONで、作り直すときは：

```sh
python scripts/fetch_anime.py FALL 2026      # AniList → data/raw/
python scripts/fetch_anime.py WINTER 2027
python scripts/build_trends.py               # ティア・各賞のデータ → data/trends.json
python scripts/validate_trends.py            # ID・出典・集計日のチェック
```

- ティアの手直しは `scripts/build_trends.py` の `TIER`、各賞のリストも同じファイルに書いてある
- `items[].id` は「見た」の記録キーなので変えない
- 「見た／読んだ／遊んだ」ボタンは `supabase/trends.sql` を SQL Editor で実行すると出る（未実行ならボタンは隠れ、一覧だけ表示）
