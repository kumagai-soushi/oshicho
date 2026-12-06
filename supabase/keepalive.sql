-- =========================================================
-- 推し帳 keepalive.sql
-- 無料プランの「7日間アクセスなしで一時停止」を防ぐための ping 関数。
-- Supabase の SQL Editor に丸ごと貼って実行する（何度実行してもOK）。
--
--   * 合言葉不要（GitHub Actions から publishable キーだけで呼ぶ）
--   * DB に軽く触るだけで、データは一切返さない（戻り値は void）
--   * 書き込みもしない
-- =========================================================

create or replace function public.oshi_ping()
returns void
language plpgsql
stable
security definer
set search_path = ''
as $$
begin
  -- テーブルに実際に触れる（中身は捨てる）
  perform 1 from public.works limit 1;
end;
$$;

revoke all on function public.oshi_ping() from public;
grant execute on function public.oshi_ping() to anon, authenticated;
