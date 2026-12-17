(() => {
'use strict';

const CFG = window.OSHI_CONFIG || {};
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const okUrl = u => /^https?:\/\//i.test(String(u || ''));
const MEDIA = ['漫画', 'アニメ', '映画', 'ドラマ', '小説', 'ゲーム', '音楽', 'その他'];
const WD = '日月火水木金土';
const REFRESH_MS = 30000;

// localStorage は使えない環境もあるので必ず try/catch
const store = {
  get: k => { try { return localStorage.getItem(k) || ''; } catch { return ''; } },
  set: (k, v) => { try { localStorage.setItem(k, v); } catch {} },
  del: k => { try { localStorage.removeItem(k); } catch {} },
};

let pass = store.get('oshi.pass');
let nick = store.get('oshi.nick');
let works = [], marks = [], meta = {}, loaded = false, lastJson = '';
let filter = 'すべて', sort = 'new', editing = null, armed = null;
let busy = 0, chain = Promise.resolve();

$('#f-media').innerHTML = MEDIA.map(m => `<option>${m}</option>`).join('');

const toast = t => {
  const e = $('#toast'); e.textContent = t; e.classList.add('show');
  clearTimeout(e._t); e._t = setTimeout(() => e.classList.remove('show'), 2200);
};
const openSheet = id => $(id).classList.add('open');
const closeSheets = () => document.querySelectorAll('.sheet').forEach(s => s.classList.remove('open'));

// ---------------------------------------------------------
// Supabase RPC（supabase-js を使わず fetch で直接呼ぶ）
// ---------------------------------------------------------
class BadPass extends Error {}

async function rpc(fn, args = {}, p = pass) {
  const res = await fetch(`${CFG.SUPABASE_URL}/rest/v1/rpc/${fn}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', apikey: CFG.SUPABASE_ANON_KEY },
    body: JSON.stringify({ pass: p, ...args }),
  });
  const text = await res.text();
  let body = null;
  try { body = text ? JSON.parse(text) : null; } catch {}
  if (!res.ok) {
    if (body && body.code === '28P01') throw new BadPass();
    throw new Error((body && body.message) || `HTTP ${res.status}`);
  }
  return body;
}

// 書き込みは1本ずつ順番に。終わったら読み直す。
function write(fn, args, msg) {
  busy++;
  const p = chain.then(async () => {
    try { await rpc(fn, args); if (msg) toast(msg); return true; }
    catch (e) {
      if (e instanceof BadPass) lock('合言葉が変わったようです。もう一度入れてください。');
      else toast('保存できませんでした');
      return false;
    } finally { busy--; }
  });
  chain = p.then(() => { if (!busy) return load(true); });
  return p;
}

async function load(force) {
  if (!pass || (busy && !force)) return;
  try {
    const d = await rpc('oshi_get');
    const json = JSON.stringify(d);
    // 変化なしなら描き直さない（短冊が毎回揺れないように）。書き込み後は必ず描き直す
    if (!force && loaded && json === lastJson) return;
    lastJson = json;
    works = d.works || []; marks = d.marks || []; meta = d.meta || {};
    loaded = true; render();
  } catch (e) {
    if (e instanceof BadPass) lock('合言葉が変わったようです。もう一度入れてください。');
    else if (!loaded) $('#hw').innerHTML = '<div class="empty">データにつながりません。通信を確認して、もう一度開いてください。</div>';
  }
}

// ---------------------------------------------------------
// 入口（合言葉 → 呼び名）
// ---------------------------------------------------------
function showGate(step, err) {
  $('#gate').hidden = false;
  $('#g-pass').hidden = step !== 'pass';
  $('#g-nick').hidden = step !== 'nick';
  $('#g-pass-in').required = step === 'pass';
  $('#g-nick-in').required = step === 'nick';
  $('#g-btn').textContent = step === 'pass' ? '入る' : 'はじめる';
  $('#g-err').textContent = err || '';
  $('#fab').hidden = true;
  setTimeout(() => (step === 'pass' ? $('#g-pass-in') : $('#g-nick-in')).focus(), 50);
}

function lock(msg) {
  pass = ''; store.del('oshi.pass');
  works = []; marks = []; meta = {}; loaded = false; lastJson = '';
  seen = []; seenLoaded = false;
  closeSheets();
  showGate('pass', msg);
}

function enter() {
  if (!pass) return showGate('pass');
  if (!nick) return showGate('nick');
  $('#gate').hidden = true;
  $('#fab').hidden = $('#p-oshi').hidden;
  load();
}

$('#gateForm').addEventListener('submit', async e => {
  e.preventDefault();
  if (!$('#g-pass').hidden) {
    const p = $('#g-pass-in').value;
    if (!p) return;
    const btn = $('#g-btn'); btn.disabled = true; $('#g-err').textContent = '';
    try {
      await rpc('oshi_get', {}, p);
      pass = p; store.set('oshi.pass', p); $('#g-pass-in').value = '';
      enter();
    } catch (err) {
      $('#g-err').textContent = err instanceof BadPass ? '合言葉が違います。' : 'つながりませんでした。通信を確認してください。';
    } finally { btn.disabled = false; }
  } else {
    const n = $('#g-nick-in').value.trim();
    if (!n) return;
    nick = n; store.set('oshi.nick', n);
    enter();
  }
});

// ---------------------------------------------------------
// 描画
// ---------------------------------------------------------
const marksOf = id => marks.filter(m => m.work_id === id);
const readers = w => marksOf(w.id).filter(m => m.read).map(m => m.nick);
const hitters = w => marksOf(w.id).filter(m => m.hit).map(m => m.nick);
const mine = id => marks.find(m => m.work_id === id && m.nick === nick) || { read: false, hit: false };
const names = a => a.length ? '（' + a.map(esc).join('、') + '）' : '';

function card(w, big) {
  const r = readers(w), h = hitters(w), my = mine(w.id);
  return `<article class="card${big ? ' big' : ''}">
    <div class="ttl">${esc(w.title)}</div>
    <div class="meta"><span class="chip">${esc(w.media || 'その他')}</span>${w.by_name ? `<span>推し：${esc(w.by_name)}</span>` : ''}${w.entry ? `<span class="entry">${esc(w.entry)}</span>` : ''}</div>
    ${w.note ? `<p class="note">${esc(w.note)}</p>` : ''}
    ${okUrl(w.link) ? `<a class="link" href="${esc(w.link)}" target="_blank" rel="noopener">読める・観られる場所 ↗</a>` : ''}
    <div class="who">読んだ ${r.length}人${names(r)}／刺さった ${h.length}人${names(h)}</div>
    <div class="acts">
      <button class="btn${my.read ? ' on' : ''}" data-act="read" data-id="${w.id}">${my.read ? '読んだ ✓' : '読んだ'}</button>
      <button class="btn hit${my.hit ? ' on' : ''}" data-act="hit" data-id="${w.id}">刺さった</button>
      <button class="btn sm" data-act="hw" data-id="${w.id}">${w.homework ? '宿題から外す' : '宿題にする'}</button>
      <button class="btn sm" data-act="edit" data-id="${w.id}">編集</button>
      <button class="btn sm${armed === w.id ? ' warn' : ''}" data-act="del" data-id="${w.id}">${armed === w.id ? '本当に削除' : '削除'}</button>
    </div></article>`;
}

function renderHeader() {
  if (meta.date && /^\d{4}-\d{2}-\d{2}$/.test(meta.date)) {
    const [y, m, dd] = meta.date.split('-').map(Number);
    $('#next').textContent = `次回：${m}月${dd}日(${WD[new Date(y, m - 1, dd).getDay()]})${meta.place ? '　' + meta.place : ''}`;
    const n = Math.ceil((new Date(meta.date + 'T00:00:00+09:00') - Date.now()) / 864e5);
    $('#days').textContent = n > 0 ? `あと${n}日` : n === 0 ? '今日！' : '';
  } else {
    $('#next').textContent = '次回：未定' + (meta.place ? '　' + meta.place : '');
    $('#days').textContent = '';
  }
}

function render() {
  renderHeader();
  if (!loaded) return;
  const hw = works.filter(w => w.homework);
  $('#hw').innerHTML = hw.length ? hw.map(w => card(w, true)).join('')
    : '<div class="empty">まだ宿題はありません。品書きから「宿題にする」を押すとここに吊るされます。</div>';

  const ms = ['すべて', ...MEDIA.filter(m => works.some(w => w.media === m))];
  if (!ms.includes(filter)) filter = 'すべて';
  $('#filters').innerHTML = ms.map(m => `<button class="btn${m === filter ? ' on' : ''}" data-filter="${m}">${m}</button>`).join('');
  $('#sorts').innerHTML = [['new', '新着'], ['hit', '刺さった順'], ['unread', '自分が未読']]
    .map(([k, l]) => `<button class="btn sm${k === sort ? ' on' : ''}" data-sort="${k}">${l}</button>`).join('');

  let list = works.filter(w => filter === 'すべて' || w.media === filter);
  if (sort === 'hit') list = [...list].sort((a, b) => hitters(b).length - hitters(a).length);
  if (sort === 'unread') list = list.filter(w => !mine(w.id).read);
  $('#cards').innerHTML = list.length ? list.map(w => card(w, false)).join('')
    : `<div class="empty">${works.length ? '該当する作品はありません。' : 'まだ何も登録されていません。右下の「推す」から最初の一作をどうぞ。'}</div>`;
}

// ---------------------------------------------------------
// シート
// ---------------------------------------------------------
function openWork(w) {
  editing = w ? w.id : null;
  $('#workTitle').textContent = w ? '推しを編集' : '推しを登録';
  $('#f-title').value = w ? w.title || '' : '';
  $('#f-media').value = w ? w.media || 'その他' : '漫画';
  $('#f-by').value = w ? w.by_name || '' : nick;
  $('#f-entry').value = w ? w.entry || '' : '';
  $('#f-note').value = w ? w.note || '' : '';
  $('#f-link').value = w ? w.link || '' : '';
  openSheet('#workSheet');
}

function openSet() {
  $('#s-nick').value = nick;
  $('#s-date').value = meta.date || '';
  $('#s-place').value = meta.place || '';
  openSheet('#setSheet');
}

// ---------------------------------------------------------
// 操作
// ---------------------------------------------------------
document.addEventListener('click', e => {
  const t = e.target.closest('button'); if (!t) return;
  if (t.dataset.close !== undefined) { closeSheets(); return; }
  if (t.dataset.tab) { switchTab(t.dataset.tab); return; }
  if (t.dataset.filter) { filter = t.dataset.filter; render(); return; }
  if (t.dataset.sort) { sort = t.dataset.sort; render(); return; }
  if (trendClick(t)) return;
  if (upClick(t)) return;

  const act = t.dataset.act, id = t.dataset.id; if (!act) return;
  const w = works.find(x => x.id === id); if (!w) return;
  if (act !== 'del') armed = null;

  if (act === 'read' || act === 'hit') {
    const my = mine(id);
    let read = my.read, hit = my.hit;
    if (act === 'read') { read = !read; if (!read) hit = false; }
    else { hit = !hit; if (hit) read = true; }
    // 先に画面へ反映してから保存
    marks = marks.filter(m => !(m.work_id === id && m.nick === nick));
    if (read || hit) marks.push({ work_id: id, nick, read, hit });
    render();
    write('oshi_mark', { p_work_id: id, p_nick: nick, p_read: read, p_hit: hit });
  } else if (act === 'hw') {
    w.homework = !w.homework; render();
    write('oshi_save_work', { p_id: id, p_homework: w.homework });
  } else if (act === 'edit') {
    openWork(w);
  } else if (act === 'del') {
    if (armed !== id) { armed = id; render(); return; }
    armed = null;
    works = works.filter(x => x.id !== id); render();
    write('oshi_delete_work', { p_id: id }, '削除しました');
  }
});

function switchTab(tab) {
  document.querySelectorAll('.tab').forEach(b => {
    const on = b.dataset.tab === tab;
    b.classList.toggle('on', on); b.setAttribute('aria-selected', on);
  });
  $('#p-oshi').hidden = tab !== 'oshi';
  $('#p-trend').hidden = tab !== 'trend';
  $('#p-up').hidden = tab !== 'up';
  $('#fab').hidden = tab !== 'oshi' || !$('#gate').hidden;
  store.set('oshi.tab', tab);
  if (tab === 'trend') openTrends();
  if (tab === 'up') openUpcoming();
}

$('#gear').onclick = openSet;
$('#fab').onclick = () => openWork(null);
document.querySelectorAll('.sheet').forEach(s => s.addEventListener('click', e => { if (e.target === s) closeSheets(); }));

$('#workForm').addEventListener('submit', e => {
  e.preventDefault();
  const title = $('#f-title').value.trim(); if (!title) return;
  const link = $('#f-link').value.trim();
  const args = {
    p_id: editing,
    p_title: title,
    p_media: $('#f-media').value,
    p_by_name: $('#f-by').value.trim(),
    p_entry: $('#f-entry').value.trim(),
    p_note: $('#f-note').value.trim(),
    p_link: okUrl(link) ? link : '',
  };
  if (!editing) { args.p_homework = false; args.p_added_by = nick; }
  closeSheets();
  write('oshi_save_work', args, editing ? '更新しました' : '登録しました');
});

$('#setForm').addEventListener('submit', e => {
  e.preventDefault();
  const n = $('#s-nick').value.trim();
  if (n && n !== nick) { nick = n; store.set('oshi.nick', n); render(); }
  const date = $('#s-date').value, place = $('#s-place').value.trim();
  if (date !== (meta.date || '')) write('oshi_set_meta', { p_key: 'date', p_value: date });
  if (place !== (meta.place || '')) write('oshi_set_meta', { p_key: 'place', p_value: place });
  meta = { ...meta, date, place }; renderHeader();
  closeSheets();
});

$('#logout').onclick = () => lock('合言葉を消しました。');

// ---------------------------------------------------------
// トレンドタブ（data/trends.json ＋ Supabase の seen）
// ---------------------------------------------------------
const CATS = [['all', '全部'], ['anime', 'アニメ'], ['movie', '映画'], ['manga', 'マンガ'], ['novel', '小説'], ['game', 'ゲーム']];
const CAT_JA = Object.fromEntries(CATS);
const VERB = { anime: '見た', movie: '見た', manga: '読んだ', novel: '読んだ', game: '遊んだ' };
const TIERS = ['SS', 'S', 'A', 'B', 'C'];
let trends = null, trendErr = false, tcat = store.get('oshi.tcat') || 'all', tsort = 'all', openItem = null;
let seen = [], seenLoaded = false, seenOk = true, seenBusy = 0;
let itemInfo = {};   // id -> { title, category }

const mdDate = d => (/^\d{4}-(\d{2})-(\d{2})$/.exec(d || '') || []).slice(1).map(Number).join('/');
const seenBy = id => seen.filter(x => x.item_id === id).map(x => x.nick);
const iSaw = id => seen.some(x => x.item_id === id && x.nick === nick);

async function openTrends() {
  if (!trends && !trendErr) {
    try {
      const r = await fetch('data/trends.json', { cache: 'no-cache' });
      if (!r.ok) throw new Error(r.status);
      trends = await r.json();
      for (const s of trends.sections) for (const it of s.items)
        if (!itemInfo[it.id]) itemInfo[it.id] = { title: it.title, category: s.category };
    } catch { trendErr = true; }
  }
  renderTrends();
  loadSeen();
}

async function loadSeen() {
  if (!pass || !seenOk || seenBusy || ($('#p-trend').hidden && $('#p-up').hidden)) return;
  try {
    const d = await rpc('oshi_get_seen');
    if (seenBusy) return;   // 押している最中に古い結果で上書きしない
    const before = JSON.stringify(seen);
    seen = d || []; seenLoaded = true;
    if (JSON.stringify(seen) !== before) renderSeen();
  } catch (e) {
    if (e instanceof BadPass) lock('合言葉が変わったようです。もう一度入れてください。');
    else if (/oshi_get_seen|function|404/i.test(e.message)) { seenOk = false; renderSeen(); }   // SQL未実行
  }
}

async function toggleSeen(id) {
  const on = !iSaw(id);
  seen = on ? [...seen, { item_id: id, nick }] : seen.filter(x => !(x.item_id === id && x.nick === nick));
  renderSeen();
  seenBusy++;
  try { await rpc('oshi_toggle_seen', { p_item_id: id, p_nick: nick, p_on: on }); }
  catch (e) {
    if (e instanceof BadPass) { lock('合言葉が変わったようです。もう一度入れてください。'); return; }
    toast('保存できませんでした');
  } finally { seenBusy--; }
  if (!seenBusy) loadSeen();
}

// seen は「見た」と「気になる」（item_id が want- で始まる）の両方を持つ。開いている方のタブだけ描き直す
function renderSeen() { renderTrends(); renderUpcoming(); }

function seenBtn(id, cat) {
  if (!seenOk) return '';
  const n = seenBy(id).length, me = iSaw(id);
  return `<button class="btn sm seen${me ? ' on' : ''}" data-seen="${esc(id)}" aria-pressed="${me}">${VERB[cat]}${me ? ' ✓' : ''}<b>${n || ''}</b></button>`;
}

function detail(it, cat) {
  const who = seenBy(it.id);
  return `<div class="tdetail">
    <div class="ttl">${esc(it.title)}</div>
    ${it.meta ? `<div class="meta">${esc(it.meta)}</div>` : ''}
    ${it.comment ? `<p class="note">${esc(it.comment)}</p>` : ''}
    ${okUrl(it.url) ? `<a class="link" href="${esc(it.url)}" target="_blank" rel="noopener">公式・作品ページ ↗</a>` : ''}
    ${seenOk ? `<div class="who">${VERB[cat]} ${who.length}人${names(who)}</div><div class="acts">${seenBtn(it.id, cat)}</div>` : ''}
  </div>`;
}

// 絞り込み・並べ替え（フェーズB）
function arrange(items) {
  let list = items;
  if (tsort === 'unseen') list = list.filter(it => !iSaw(it.id));
  if (tsort === 'popular') list = [...list].sort((a, b) => seenBy(b.id).length - seenBy(a.id).length);
  return list;
}

function tierHtml(s) {
  const list = arrange(s.items);
  const key = it => `${s.id}:${it.id}`;
  const rows = TIERS.map(t => {
    const its = list.filter(it => it.tier === t);
    if (!its.length) return '';
    const open = its.find(it => key(it) === openItem);
    return `<div class="trow"><div class="tlab t-${t}">${t}</div><div class="tchips">${its.map(it => {
      const n = seenBy(it.id).length;
      return `<button class="tchip${iSaw(it.id) ? ' me' : ''}${key(it) === openItem ? ' open' : ''}" data-item="${esc(key(it))}" aria-expanded="${key(it) === openItem}">${esc(it.title)}${n ? `<b>${n}</b>` : ''}</button>`;
    }).join('')}</div></div>${open ? detail(open, s.category) : ''}`;
  }).join('');
  return rows ? `<div class="tier">${rows}</div>` : '<div class="empty sm">該当なし</div>';
}

function rankHtml(s) {
  const list = arrange(s.items);
  const key = it => `${s.id}:${it.id}`;
  if (!list.length) return '<div class="empty sm">該当なし</div>';
  return `<ol class="rank">${list.map(it => `<li class="${iSaw(it.id) ? 'me' : ''}">
      <button class="rbody" data-item="${esc(key(it))}" aria-expanded="${key(it) === openItem}">
        <span class="rno">${s.kind === 'ranking' && it.rank ? it.rank : '・'}</span>
        <span class="rtx"><span class="rt">${esc(it.title)}</span>${it.meta ? `<span class="rm">${esc(it.meta)}</span>` : ''}</span>
      </button>${seenBtn(it.id, s.category)}
      ${key(it) === openItem ? detail(it, s.category) : ''}
    </li>`).join('')}</ol>`;
}

function summaryHtml() {
  if (!seenOk || !seenLoaded) return '';
  const mineIds = new Set(seen.filter(x => x.nick === nick).map(x => x.item_id));
  const per = CATS.slice(1).map(([c, l]) => {
    const n = [...mineIds].filter(id => itemInfo[id] && itemInfo[id].category === c).length;
    return `${l} ${n}`;
  }).join('／');
  const count = {};
  for (const x of seen) if (itemInfo[x.item_id]) count[x.item_id] = (count[x.item_id] || 0) + 1;
  const top = Object.entries(count).sort((a, b) => b[1] - a[1]).slice(0, 5);
  return `<div class="tsum">
    <div class="tsum-me"><b>${esc(nick)}</b>さんの記録：${per}</div>
    ${top.length ? `<div class="tsum-h">会で一番見られてる Top5</div><ol class="tsum-top">${top.map(([id, n]) =>
      `<li><span>${esc(itemInfo[id].title)}</span><small>${CAT_JA[itemInfo[id].category]}</small><b>${n}人</b></li>`).join('')}</ol>`
      : '<div class="tsum-h">まだ誰も押していません。見た作品を押してみてください。</div>'}
  </div>`;
}

function renderTrends() {
  if ($('#p-trend').hidden) return;
  if (trendErr) { $('#tr-body').innerHTML = '<div class="empty">トレンドを読み込めませんでした。通信を確認して開き直してください。</div>'; return; }
  if (!trends) return;
  if (!CAT_JA[tcat]) tcat = 'all';
  $('#tr-head').textContent = `${trends.period}のトレンド（${mdDate(trends.asOf)}時点）`;
  $('#tr-cats').innerHTML = CATS.map(([k, l]) => `<button class="btn${k === tcat ? ' on' : ''}" data-tcat="${k}">${l}</button>`).join('');
  $('#tr-sorts').hidden = !seenOk;
  $('#tr-sorts').innerHTML = [['all', '全部'], ['unseen', '自分が未見'], ['popular', 'みんなが見た順']]
    .map(([k, l]) => `<button class="btn sm${k === tsort ? ' on' : ''}" data-tsort="${k}">${l}</button>`).join('');
  $('#tr-sum').innerHTML = summaryHtml();
  const secs = trends.sections.filter(s => tcat === 'all' || s.category === tcat);
  $('#tr-body').innerHTML = secs.map(s => `<section class="tsec">
      <h3>${esc(s.title)}</h3>
      <div class="tsrc">${okUrl(s.source.url) ? `<a href="${esc(s.source.url)}" target="_blank" rel="noopener">出典：${esc(s.source.name)} ↗</a>` : ''}<span>${mdDate(s.asOf)}時点</span></div>
      ${s.note ? `<p class="hint">${esc(s.note)}</p>` : ''}
      ${s.kind === 'tier' ? tierHtml(s) : rankHtml(s)}
    </section>`).join('') || '<div class="empty">このカテゴリはまだありません。</div>';
}

function trendClick(t) {
  if (t.dataset.tcat) { tcat = t.dataset.tcat; store.set('oshi.tcat', tcat); openItem = null; renderTrends(); return true; }
  if (t.dataset.tsort) { tsort = t.dataset.tsort; renderTrends(); return true; }
  if (t.dataset.item) { openItem = openItem === t.dataset.item ? null : t.dataset.item; renderTrends(); return true; }
  if (t.dataset.seen) { toggleSeen(t.dataset.seen); return true; }
  return false;
}

// ---------------------------------------------------------
// 期待の新作タブ（data/upcoming.json）
// ---------------------------------------------------------
const UCATS = [['all', '全部'], ['anime', 'アニメ'], ['movie', '映画'], ['other', 'その他']];
const EXPECTS = ['本命', '注目', 'ダークホース', 'その他'];
const EXP_CLS = { '本命': 'e-1', '注目': 'e-2', 'ダークホース': 'e-3', 'その他': 'e-4' };
const SOON_DAYS = 30, SOON_MAX = 8;
let up = null, upErr = false, ucat = store.get('oshi.ucat') || 'all', usort = 'all', uOpen = null, uMore = {};

// 端末の日付（YYYY-MM-DD）と、日付どうしの日数差
const todayIso = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
const dayDiff = (a, b) => Math.round((Date.parse(b + 'T00:00:00Z') - Date.parse(a + 'T00:00:00Z')) / 86400000);
const ucatOk = (s, c) => c === 'all' || (c === 'other' ? !['anime', 'movie'].includes(s.category) : s.category === c);

async function openUpcoming() {
  if (!up && !upErr) {
    try {
      const r = await fetch('data/upcoming.json', { cache: 'no-cache' });
      if (!r.ok) throw new Error(r.status);
      up = await r.json();
    } catch { upErr = true; }
  }
  renderUpcoming();
  loadSeen();
}

// 「気になる」（フェーズD）：既存の seen に item_id = "want-" + 作品ID で記録する
const WANT = 'want-';
const wantBy = id => seenBy(WANT + id);
const iWant = id => iSaw(WANT + id);

function wantBtn(id) {
  if (!seenOk) return '';
  const n = wantBy(id).length, me = iWant(id);
  return `<button class="btn sm seen want${me ? ' on' : ''}" data-want="${esc(id)}" aria-pressed="${me}">気になる${me ? ' ✓' : ''}<b>${n || ''}</b></button>`;
}

function uArrange(items) {
  if (!seenOk) return items;
  let list = items;
  if (usort === 'mine') list = list.filter(it => iWant(it.id));
  if (usort === 'popular') list = [...list].sort((a, b) => wantBy(b.id).length - wantBy(a.id).length);
  return list;
}

function uSummaryHtml() {
  if (!seenOk || !seenLoaded || !up) return '';
  const info = {};
  for (const s of up.sections) for (const it of s.items) if (!info[it.id]) info[it.id] = it.title;
  const count = {};
  let mineN = 0;
  for (const x of seen) {
    if (!x.item_id.startsWith(WANT)) continue;
    const id = x.item_id.slice(WANT.length);
    if (!info[id]) continue;
    count[id] = (count[id] || 0) + 1;
    if (x.nick === nick) mineN++;
  }
  const top = Object.entries(count).sort((a, b) => b[1] - a[1]).slice(0, 5);
  return `<div class="tsum">
    <div class="tsum-me"><b>${esc(nick)}</b>さんの気になる：${mineN}本</div>
    ${top.length ? `<div class="tsum-h">会で一番気になられてる Top5</div><ol class="tsum-top">${top.map(([id, n]) =>
      `<li><span>${esc(info[id])}</span><b>${n}人</b></li>`).join('')}</ol>`
      : '<div class="tsum-h">まだ誰も押していません。気になる作品を押してみてください。</div>'}
  </div>`;
}

function uDetail(it) {
  const who = wantBy(it.id);
  return `<div class="tdetail">
    <div class="ttl">${esc(it.title)}</div>
    <div class="meta">${esc([it.dateLabel, it.meta].filter(Boolean).join('／'))}</div>
    ${it.comment ? `<p class="note">${esc(it.comment)}</p>` : ''}
    ${okUrl(it.url) ? `<a class="link" href="${esc(it.url)}" target="_blank" rel="noopener">公式・作品ページ ↗</a>` : ''}
    ${seenOk ? `<div class="who">気になる ${who.length}人${names(who)}</div><div class="acts">${wantBtn(it.id)}</div>` : ''}
  </div>`;
}

function soonHtml(secs) {
  const today = todayIso(), seenIds = new Set(), list = [];
  for (const s of secs) for (const it of s.items) {
    if (!it.date || seenIds.has(it.id) || it.expect === 'その他') continue;   // 冬アニメは期待度つきだけ
    const n = dayDiff(today, it.date);
    if (n < 0 || n > SOON_DAYS) continue;
    seenIds.add(it.id); list.push({ it, n, s });
  }
  list.sort((a, b) => a.n - b.n || (a.it.title < b.it.title ? -1 : 1));
  if (!list.length) return '';
  const key = x => `soon:${x.it.id}`;
  return `<section class="tsec"><h3>もうすぐ公開</h3>
    <p class="hint">今日から${SOON_DAYS}日以内に始まるもの（日付順・最大${SOON_MAX}件。冬アニメは本命〜ダークホースのみ）</p>
    <ol class="rank soon">${list.slice(0, SOON_MAX).map(x => `<li>
      <button class="rbody" data-uitem="${esc(key(x))}" aria-expanded="${key(x) === uOpen}">
        <span class="udate">${esc(x.it.dateLabel)}</span>
        <span class="rtx"><span class="rt">${esc(x.it.title)}</span><span class="rm">${esc(x.s.title)}</span></span>
      </button><span class="cd${x.n <= 7 ? ' near' : ''}">${x.n === 0 ? '今日！' : `あと${x.n}日`}</span>
      ${key(x) === uOpen ? uDetail(x.it) : ''}
    </li>`).join('')}</ol></section>`;
}

function expectHtml(s) {
  const key = it => `${s.id}:${it.id}`;
  const rows = EXPECTS.map(e => {
    const its = uArrange(s.items).filter(it => it.expect === e);
    if (!its.length) return '';
    const fold = e === 'その他' && !uMore[s.id] && usort !== 'mine';
    const open = its.find(it => key(it) === uOpen);
    const chips = fold
      ? `<button class="tchip more" data-umore="${esc(s.id)}" aria-expanded="false">${its.length}本を表示 ▼</button>`
      : its.map(it => {
          const n = seenOk ? wantBy(it.id).length : 0;
          return `<button class="tchip${seenOk && iWant(it.id) ? ' me' : ''}${key(it) === uOpen ? ' open' : ''}" data-uitem="${esc(key(it))}" aria-expanded="${key(it) === uOpen}">${esc(it.title)}${n ? `<b>${n}</b>` : ''}</button>`;
        }).join('')
        + (e === 'その他' && usort !== 'mine' ? `<button class="tchip more" data-umore="${esc(s.id)}" aria-expanded="true">たたむ ▲</button>` : '');
    return `<div class="trow"><div class="tlab ulab ${EXP_CLS[e]}">${e === 'ダークホース' ? 'ダーク<br>ホース' : e}</div><div class="tchips">${chips}</div></div>${open ? uDetail(open) : ''}`;
  }).join('');
  return rows ? `<div class="tier">${rows}</div>` : '<div class="empty sm">該当なし</div>';
}

function itemRow(s, it, showDate) {
  const key = `${s.id}:${it.id}`;
  return `<li class="${seenOk && iWant(it.id) ? 'me' : ''}"><button class="rbody" data-uitem="${esc(key)}" aria-expanded="${key === uOpen}">
      ${showDate ? `<span class="udate">${esc(it.dateLabel)}</span>` : ''}
      <span class="rtx"><span class="rt">${esc(it.title)}</span><span class="rm">${esc([showDate ? '' : it.dateLabel, it.meta].filter(Boolean).join('／'))}</span></span>
    </button>${wantBtn(it.id)}${key === uOpen ? uDetail(it) : ''}</li>`;
}

// 公開日順：月ごとの見出し。日付のないものは「時期未定」にまとめる
function scheduleHtml(s) {
  const items = uArrange(s.items);
  if (!items.length) return '<div class="empty sm">該当なし</div>';
  if (usort === 'popular') return `<ol class="rank">${items.map(it => itemRow(s, it, true)).join('')}</ol>`;   // 気になる順は月で分けない
  const groups = [], byKey = {};
  let lastYear = null;
  for (const it of items) {
    let k, label;
    if (it.date) {
      const [y, m] = it.date.split('-').map(Number);
      k = `${y}-${m}`;
      label = y !== lastYear ? `${y}年${m}月` : `${m}月`;
    } else { k = 'tbd'; label = '時期未定'; }
    if (!byKey[k]) { byKey[k] = { label, items: [] }; groups.push(byKey[k]); if (it.date) lastYear = Number(it.date.slice(0, 4)); }
    byKey[k].items.push(it);
  }
  return groups.map(g => `<div class="umonth">${esc(g.label)}</div>
    <ol class="rank">${g.items.map(it => itemRow(s, it, !!it.date)).join('')}</ol>`).join('');
}

function listHtml(s) {
  const items = uArrange(s.items);
  return items.length ? `<ol class="rank">${items.map(it => itemRow(s, it, false)).join('')}</ol>` : '<div class="empty sm">該当なし</div>';
}

function renderUpcoming() {
  if ($('#p-up').hidden) return;
  if (upErr) { $('#up-body').innerHTML = '<div class="empty">期待の新作を読み込めませんでした。通信を確認して開き直してください。</div>'; return; }
  if (!up) return;
  if (!UCATS.some(([k]) => k === ucat)) ucat = 'all';
  $('#up-head').textContent = `${up.period}（${mdDate(up.asOf)}時点）`;
  $('#up-cats').innerHTML = UCATS.map(([k, l]) => `<button class="btn${k === ucat ? ' on' : ''}" data-ucat="${k}">${l}</button>`).join('');
  $('#up-sorts').hidden = !seenOk;
  $('#up-sorts').innerHTML = [['all', '全部'], ['popular', '気になる順'], ['mine', '自分の気になる']]
    .map(([k, l]) => `<button class="btn sm${k === usort ? ' on' : ''}" data-usort="${k}">${l}</button>`).join('');
  $('#up-sum').innerHTML = uSummaryHtml();
  const secs = up.sections.filter(s => ucatOk(s, ucat));
  $('#up-soon').innerHTML = usort === 'all' ? soonHtml(secs) : '';
  $('#up-body').innerHTML = secs.map(s => `<section class="tsec">
      <h3>${esc(s.title)}</h3>
      <div class="tsrc">${okUrl(s.source.url) ? `<a href="${esc(s.source.url)}" target="_blank" rel="noopener">出典：${esc(s.source.name)} ↗</a>` : ''}<span>${mdDate(s.asOf)}時点</span></div>
      ${s.note ? `<p class="hint">${esc(s.note)}</p>` : ''}
      ${s.kind === 'expect' ? expectHtml(s) : s.kind === 'schedule' ? scheduleHtml(s)
        : listHtml(s)}
    </section>`).join('') || '<div class="empty">このカテゴリはまだありません。</div>';
}

function upClick(t) {
  if (t.dataset.ucat) { ucat = t.dataset.ucat; store.set('oshi.ucat', ucat); uOpen = null; renderUpcoming(); return true; }
  if (t.dataset.usort) { usort = t.dataset.usort; renderUpcoming(); return true; }
  if (t.dataset.want) { toggleSeen(WANT + t.dataset.want); return true; }
  if (t.dataset.umore) { uMore[t.dataset.umore] = !uMore[t.dataset.umore]; renderUpcoming(); return true; }
  if (t.dataset.uitem) { uOpen = uOpen === t.dataset.uitem ? null : t.dataset.uitem; renderUpcoming(); return true; }
  return false;
}

// 画面に戻った時・30秒ごとに読み直し
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') { load(); renderHeader(); loadSeen(); } });
window.addEventListener('pageshow', e => { if (e.persisted) load(); });
setInterval(() => { if (document.visibilityState === 'visible') { load(); loadSeen(); } }, REFRESH_MS);

// ---------------------------------------------------------
// 起動
// ---------------------------------------------------------
if (!CFG.SUPABASE_URL || !CFG.SUPABASE_ANON_KEY || /ここに/.test(CFG.SUPABASE_ANON_KEY)) {
  $('#gate').hidden = false;
  $('#g-pass').hidden = true; $('#g-btn').hidden = true;
  $('#g-err').textContent = 'config.js に接続先（URLとpublishableキー）が設定されていません。';
} else {
  enter();
  if (['trend', 'up'].includes(store.get('oshi.tab'))) switchTab(store.get('oshi.tab'));
}
})();
