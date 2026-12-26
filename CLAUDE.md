# oshicho

サブカル会の推し共有ウェブアプリ（Public リポジトリ / GitHub Pages 公開）。

## 構成・技術スタック

- フロント: ビルドなしの素の HTML / CSS / JS（`index.html`, `style.css`, `app.js`, `config.js`）＋ supabase-js（CDN）
- DB: Supabase（RLS で直接アクセス禁止、合言葉チェック付き RPC 経由のみ。定義は `supabase/`）
- トレンドデータ: `scripts/` で `data/trends.json` を生成（詳細は `README.md`・`TRENDS_PLAN.md`）

## 守ること

- Public リポジトリのため、合言葉・DB パスワード・`service_role` / `secret` キー・個人情報は絶対にコードやドキュメントに書かない
- `data/trends.json` の `items[].id` は「見た」の記録キーなので変更しない
- ビルドツールやフレームワークを勝手に導入しない
- 作業の区切りでは、必要なら `PLAN.md` や関連ドキュメントの現在地・次の一手を短く更新する
- Git のコミット・push は私が頼んだときだけ行う

## 応答スタイル

- 日本語で簡潔に。前置きは短く、結論を先に
- トークン消費は少なめを心がける
