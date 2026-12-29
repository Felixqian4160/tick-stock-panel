/**
 * hb.progress — Hermes 进度面板（TSP Page Pack v1，只读，单文件 ES 模块，零依赖）
 *
 * 目的：在 TSP 前端承载只读进度面板，展示 Hermes 对 TSP 的操作与当前进度。
 * 数据源：ext_data 快照表 hb_progress（scripts/r76_publish_progress.py 发布；
 *         数字来自 out/*.json + registry + git log，不重算判据）。
 *
 * 契约（docs/page-sdk.md apiVersion 1）：
 *   - export default 清单；扩展 id 带命名空间 hb.progress（存储 id hb_progress）
 *   - routes[].path 非根静态绝对路径
 *   - mount(el, ctx) 返回清理函数
 *   - 只读：不调用任何写接口，不触发重算，不改参数
 * 视图（8 个）：总览 / 判据与验收 / 操作链 / 轮次时间线 / 目标与证据 / 闭环模拟 / 数据与因子 / 待办与决策
 *   —— 视图即为 section 分组；数据缺失显示「缺 xxx」不编造。
 */

const TABS = [
  { key: 'overview', label: '总览' },
  { key: 'criterion', label: '判据与验收' },
  { key: 'chain', label: '操作链' },
  { key: 'round', label: '轮次时间线' },
  { key: 'target', label: '目标与证据' },
  { key: 'paper', label: '闭环模拟' },
  { key: 'data', label: '数据与因子' },
  { key: 'todo', label: '待办与决策' },
]

const S = {
  page: { padding: '20px 24px', fontFamily: 'inherit', minHeight: '100%' },
  h1: { fontSize: 18, fontWeight: 600, margin: '0 0 4px' },
  sub: { fontSize: 12, opacity: 0.6, margin: '0 0 14px' },
  tabs: { display: 'flex', flexWrap: 'wrap', gap: 4, marginBottom: 16, borderBottom: '1px solid rgba(125,125,125,0.22)' },
  card: { padding: '12px 14px', borderRadius: 12, border: '1px solid rgba(125,125,125,0.22)', background: 'rgba(125,125,125,0.05)', marginBottom: 10 },
  k: { fontSize: 11.5, opacity: 0.62 },
  v: { fontSize: 15, fontWeight: 600, fontVariantNumeric: 'tabular-nums', whiteSpace: 'pre-wrap' },
  detail: { fontSize: 12, opacity: 0.78, lineHeight: 1.65, marginTop: 6, whiteSpace: 'pre-wrap', wordBreak: 'break-word' },
  src: { fontSize: 11, opacity: 0.5, marginTop: 6, wordBreak: 'break-all' },
  err: { padding: '10px 14px', borderRadius: 10, background: 'rgba(220,38,38,0.10)', border: '1px solid rgba(220,38,38,0.35)', fontSize: 13 },
  btn: { height: 30, padding: '0 12px', fontSize: 12, cursor: 'pointer', borderRadius: 8, border: '1px solid rgba(125,125,125,0.35)', background: 'transparent', color: 'inherit' },
  row: { display: 'flex', alignItems: 'flex-start', gap: 10, padding: '8px 0', borderBottom: '1px solid rgba(125,125,125,0.14)' },
  badge: { fontSize: 11, padding: '1px 8px', borderRadius: 999, border: '1px solid rgba(125,125,125,0.35)', whiteSpace: 'nowrap' },
}

function el(tag, css, text) {
  const e = document.createElement(tag)
  if (css) e.style.cssText = css
  if (text != null) e.textContent = text
  return e
}

const BADGE = {
  ok: { t: '✓ ok', c: 'rgba(22,163,74,0.9)', b: 'rgba(22,163,74,0.35)', bg: 'rgba(22,163,74,0.10)' },
  warn: { t: '! warn', c: 'rgba(202,138,4,0.95)', b: 'rgba(202,138,4,0.35)', bg: 'rgba(202,138,4,0.10)' },
  no: { t: '✗ no', c: 'rgba(220,38,38,0.9)', b: 'rgba(220,38,38,0.35)', bg: 'rgba(220,38,38,0.10)' },
  info: { t: '· info', c: 'rgba(120,120,120,0.9)', b: 'rgba(125,125,125,0.3)', bg: 'rgba(125,125,125,0.08)' },
}

function badge(status) {
  const b = BADGE[status] || BADGE.info
  const e = el('span', '', b.t)
  e.style.cssText = `font-size:11px;padding:1px 8px;border-radius:999px;border:1px solid ${b.b};background:${b.bg};color:${b.c};white-space:nowrap`
  return e
}

function cardFor(row) {
  const c = el('div')
  c.style.cssText = 'padding:12px 14px;border-radius:12px;border:1px solid rgba(125,125,125,0.22);background:rgba(125,125,125,0.05);margin-bottom:10px'
  const head = el('div')
  head.style.cssText = 'display:flex;align-items:center;gap:8px;flex-wrap:wrap'
  head.appendChild(el('span', 'font-size:12px;opacity:0.62', row.title || ''))
  head.appendChild(badge(row.status))
  c.appendChild(head)
  if (row.value) c.appendChild(el('div', 'font-size:15px;font-weight:600;margin-top:4px;white-space:pre-wrap;word-break:break-word', row.value))
  if (row.detail) c.appendChild(el('div', 'font-size:12px;opacity:0.78;line-height:1.65;margin-top:6px;white-space:pre-wrap;word-break:break-word', row.detail))
  if (row.source) c.appendChild(el('div', 'font-size:11px;opacity:0.5;margin-top:6px;word-break:break-all', 'source: ' + row.source))

  const ops = el('div', 'display:flex;gap:8px;align-items:center;margin-top:6px;flex-wrap:wrap')
  if (row.source) {
    const cp = document.createElement('button')
    cp.textContent = '复制来源'
    cp.style.cssText = 'height:22px;padding:0 8px;font-size:11px;cursor:pointer;border-radius:6px;border:1px solid rgba(125,125,125,0.3);background:transparent;color:inherit'
    cp.addEventListener('click', () => {
      const done = () => { cp.textContent = '已复制 ✓' }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(row.source).then(done, () => {})
      }
    })
    ops.appendChild(cp)
  }
  if (row.section === 'todo') {
    const rk = 'hb_progress_read:' + row.symbol
    const rd = document.createElement('button')
    const setTxt = () => { rd.textContent = localStorage.getItem(rk) ? '已阅 ✓' : '标已阅' }
    setTxt()
    rd.style.cssText = 'height:22px;padding:0 8px;font-size:11px;cursor:pointer;border-radius:6px;border:1px solid rgba(125,125,125,0.3);background:transparent;color:inherit'
    rd.addEventListener('click', () => {
      if (localStorage.getItem(rk)) localStorage.removeItem(rk); else localStorage.setItem(rk, '1')
      setTxt()
    })
    ops.appendChild(rd)
  }
  if (ops.childNodes.length) c.appendChild(ops)

  const det = document.createElement('details')
  det.style.cssText = 'margin-top:6px'
  const sm = document.createElement('summary')
  sm.textContent = '原始 JSON'
  sm.style.cssText = 'cursor:pointer;font-size:11.5px;opacity:0.65'
  det.appendChild(sm)
  det.appendChild(el('pre', 'font-size:11px;opacity:0.8;white-space:pre-wrap;word-break:break-all;margin:4px 0 0', JSON.stringify(row, null, 2)))
  c.appendChild(det)
  return c
}

async function fetchRows(ctx) {
  if (!ctx.api || !ctx.api.extDataRows) throw new Error('宿主 ctx.api 未暴露 extDataRows')
  const r = await ctx.api.extDataRows('hb_progress', { limit: 5000 })
  return { rows: (r && r.rows) || [], date: (r && r.date) || '' }
}

function bySection(rows, section) {
  return rows.filter(x => x.section === section).sort((a, b) => (a.seq ?? 0) - (b.seq ?? 0))
}

function renderOverview(host, rows) {
  const items = bySection(rows, 'overview')
  if (!items.length) { host.appendChild(el('div', 'font-size:13px;opacity:0.65', 'overview 段为空')); return }
  items.forEach(it => host.appendChild(cardFor(it)))
}

function renderCriterion(host, rows) {
  const items = bySection(rows, 'criterion')
  const GRADES = new Set(['PASS', 'PASS_WITH_GAPS', 'PARTIAL', 'FAIL'])
  const acc = items.filter(x => GRADES.has(String(x.value)))
  const cnt = { PASS: 0, PASS_WITH_GAPS: 0, PARTIAL: 0, FAIL: 0 }
  acc.forEach(x => { if (cnt[x.value] != null) cnt[x.value] += 1 })
  const sum = el('div', 'font-size:12px;opacity:0.75;margin-bottom:10px',
    `逐项实测：PASS ${cnt.PASS} / PASS_WITH_GAPS ${cnt.PASS_WITH_GAPS} / PARTIAL ${cnt.PARTIAL} / FAIL ${cnt.FAIL}（四档直显）`)
  host.appendChild(sum)

  const gaps = acc.filter(x => x.value !== 'PASS')
  const gc = el('div', 'margin-bottom:12px')
  gc.appendChild(el('div', 'font-size:13px;font-weight:600;margin-bottom:6px',
    `缺口直接展开（${gaps.length} 条：PASS_WITH_GAPS / PARTIAL / FAIL）`))
  gaps.forEach(x => gc.appendChild(cardFor(x)))
  host.appendChild(gc)

  items.filter(x => x.value === 'PASS').forEach(x => {
    const ln = el('div', 'display:flex;gap:8px;align-items:center;padding:4px 0;border-bottom:1px solid rgba(125,125,125,0.12);font-size:12px')
    ln.appendChild(badge('ok'))
    ln.appendChild(el('span', 'font-weight:600', x.title))
    ln.appendChild(el('span', 'opacity:0.55;font-size:11px', x.source || ''))
    host.appendChild(ln)
  })
}

function genericList(host, steps, rows, opts) {
  const items = bySection(rows, steps)
  if (!items.length) { host.appendChild(el('div', 'font-size:13px;opacity:0.65', `${steps} 段为空`)); return }
  if (!opts || !opts.table) { items.forEach(it => host.appendChild(cardFor(it))); return }
  const tb = el('table', 'width:100%;border-collapse:collapse;font-size:12.5px')
  const hd = el('tr')
  ;(opts.headers || []).forEach(h => {
    const th = el('th', 'text-align:left;padding:6px 8px;border-bottom:1px solid rgba(125,125,125,0.3);opacity:0.7', h)
    hd.appendChild(th)
  })
  tb.appendChild(hd)
  items.forEach(it => {
    const tr = el('tr')
    opts.cells(it).forEach(c => {
      const td = el('td', 'padding:6px 8px;border-bottom:1px solid rgba(125,125,125,0.14);vertical-align:top')
      if (c instanceof Node) td.appendChild(c); else td.textContent = c == null ? '' : String(c)
      tr.appendChild(td)
    })
    tb.appendChild(tr)
  })
  host.appendChild(tb)
}

function buildPage(hostEl, ctx) {
  let alive = true
  let rows = []
  const root = el('div')
  root.style.cssText = 'padding:20px 24px;font-family:inherit;min-height:100%'
  hostEl.appendChild(root)

  root.appendChild(el('h1', 'font-size:18px;font-weight:600;margin:0 0 4px', '进度面板'))
  const sub = el('p', 'font-size:12px;opacity:0.6;margin:0 0 14px',
    'hb.progress · Page Pack v1 · 只读 · 数据来自 ext_data 快照表 hb_progress（不重算判据、不写 TSP 状态）')
  root.appendChild(sub)

  const bar = el('div', 'display:flex;align-items:center;gap:10px;margin-bottom:12px')
  const refresh = document.createElement('button')
  refresh.textContent = '刷新'
  refresh.style.cssText = 'height:30px;padding:0 12px;font-size:12px;cursor:pointer;border-radius:8px;border:1px solid rgba(125,125,125,0.35);background:transparent;color:inherit'
  const msg = el('span', 'font-size:12px;opacity:0.6', '')
  bar.appendChild(refresh)
  bar.appendChild(msg)
  root.appendChild(bar)

  const tabs = el('div', 'display:flex;flex-wrap:wrap;gap:4px;margin-bottom:16px;border-bottom:1px solid rgba(125,125,125,0.22)')
  root.appendChild(tabs)
  const panel = el('div')
  root.appendChild(panel)

  let active = 'overview'
  const btns = {},
    views = {
      overview: renderOverview,
      criterion: renderCriterion,
      chain: (h, rs) => genericList(h, 'chain', rs, null),
      round: (h, rs) => genericList(h, 'round', rs, null),
      target: (h, rs) => genericList(h, 'target', rs, null),
      paper: (h, rs) => genericList(h, 'paper', rs, null),
      data: (h, rs) => genericList(h, 'data', rs, null),
      todo: (h, rs) => genericList(h, 'todo', rs, null),
    }

  const draw = () => {
    Object.entries(btns).forEach(([k, b]) => {
      const on = k === active
      b.style.borderBottom = '2px solid ' + (on ? 'var(--accent,#3b82f6)' : 'transparent')
      b.style.opacity = on ? '1' : '0.65'
    })
    panel.innerHTML = ''
    try {
      views[active](panel, rows)
    } catch (e) {
      panel.appendChild(el('div', 'padding:10px 14px;border-radius:10px;background:rgba(220,38,38,0.10);border:1px solid rgba(220,38,38,0.35);font-size:13px',
        '渲染失败：' + (e && e.message ? e.message : e)))
    }
  }

  TABS.forEach(t => {
    const b = document.createElement('button')
    b.textContent = t.label
    b.style.cssText = 'height:34px;padding:0 12px;font-size:13px;cursor:pointer;background:none;border:none;border-bottom:2px solid transparent;color:inherit'
    b.addEventListener('click', () => { active = t.key; draw(); probe() })
    btns[t.key] = b
    tabs.appendChild(b)
  })

  let snapDate = ''

  const probe = async () => {
    try {
      const r = await ctx.api.extDataRows('hb_progress', { limit: 1 })
      const d = (r && r.date) || ''
      if (d && snapDate && d !== snapDate) {
        msg.textContent = `有新产物（快照时间 ${d}），点刷新；当前显示为旧快照 —— 面板缓存过期`
      }
    } catch (e) { /* 探测失败不影响已渲染内容 */ }
  }

  const load = async () => {
    msg.textContent = '读取 hb_progress 快照…'
    try {
      const got = await fetchRows(ctx)
      rows = got.rows
      snapDate = got.date || snapDate
      if (!alive) return
      msg.textContent = `snapshot rows=${rows.length} · 快照时间 ${snapDate || '—'}（点刷新重读；不自动轮询）`
      draw()
    } catch (e) {
      msg.textContent = ''
      panel.innerHTML = ''
      panel.appendChild(el('div', 'padding:10px 14px;border-radius:10px;background:rgba(220,38,38,0.10);border:1px solid rgba(220,38,38,0.35);font-size:13px',
        '读取失败：' + (e && e.message ? e.message : e)))
    }
  }

  refresh.addEventListener('click', load)
  load()
  return () => { alive = false; hostEl.innerHTML = '' }
}

const extension = {
  id: 'hb.progress',
  apiVersion: 1,
  routes: [{
    id: 'hb-progress',
    path: '/hb-progress',
    mount: (hostEl, ctx) => buildPage(hostEl, ctx),
  }],
  navigation: [
    { id: 'hb-progress-nav', routeId: 'hb-progress', label: '进度面板', icon: 'Activity' },
  ],
}

export default extension
