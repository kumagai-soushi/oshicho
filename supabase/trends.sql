-- =========================================================
-- 推し帳 trends.sql（トレンドタブの「見た／読んだ／遊んだ」）
-- Supabase の SQL Editor に丸ごと貼って実行する（何度実行してもOK・データは消えない）。
-- 先に schema.sql（oshi_check がある状態）を実行しておくこと。
--
-- 守り方は schema.sql と同じ：
--   * テーブルは RLS 有効・ポリシーなし ＋ 権限剥奪 → 直接は読み書きできない
--   * 読み書きは oshi_* 関数（security definer）だけ。先頭で合言葉チェック
--
-- 確認：select public.oshi_get_seen('合言葉');  → [] が返ればOK
-- =========================================================

create table if not exists public.seen (
  item_id    text not null check (item_id ~ '^[a-z0-9-]{1,100}$'),
  nick       text not null check (char_length(nick) between 1 and 30),
  created_at timestamptz not null default now(),
  primary key (item_id, nick)
);

alter table public.seen enable row level security;   -- ポリシーなし＝直接アクセス禁止
revoke all on table public.seen from public, anon, authenticated;

-- 全部まとめて取得：[{item_id, nick}, ...]
create or replace function public.oshi_get_seen(pass text)
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $$
begin
  perform public.oshi_check(pass);
  return coalesce((
    select jsonb_agg(jsonb_build_object('item_id', s.item_id, 'nick', s.nick) order by s.created_at)
    from public.seen s), '[]'::jsonb);
end;
$$;

-- on = true なら記録（重複は無視）、false なら取り消し
create or replace function public.oshi_toggle_seen(pass text, p_item_id text, p_nick text, p_on boolean)
returns void
language plpgsql
volatile
security definer
set search_path = ''
as $$
declare
  v_item text := btrim(coalesce(p_item_id, ''));
  v_nick text := btrim(coalesce(p_nick, ''));
begin
  perform public.oshi_check(pass);

  if v_item !~ '^[a-z0-9-]{1,100}$' then
    raise exception '作品IDが不正です' using errcode = '22023';
  end if;
  if char_length(v_nick) not between 1 and 30 then
    raise exception '呼び名は1〜30文字です' using errcode = '22023';
  end if;

  if coalesce(p_on, false) then
    insert into public.seen (item_id, nick) values (v_item, v_nick)
    on conflict (item_id, nick) do nothing;
  else
    delete from public.seen where item_id = v_item and nick = v_nick;
  end if;
end;
$$;

revoke all on function
  public.oshi_get_seen(text),
  public.oshi_toggle_seen(text, text, text, boolean)
from public;

grant execute on function
  public.oshi_get_seen(text),
  public.oshi_toggle_seen(text, text, text, boolean)
to anon, authenticated;
