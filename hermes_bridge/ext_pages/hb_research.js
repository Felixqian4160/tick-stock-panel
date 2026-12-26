/**
 * hb.research — 研究线数据面板（TSP Page Pack v1，单文件 ES 模块，零依赖零构建）
 *
 * 目的：让验收包第 13 项要求的六类数据在 **TSP 前端本身** 可查——
 *   因子值/因子库 · 因子 IC（Rank IC/IR/胜率/t值）· 策略候选 · 回测指标 ·
 *   模拟账户净值 · 持仓/委托/成交。
 *
 * 契约遵循 docs/page-sdk.md（apiVersion 1）：
 *   - default 导出清单对象；id 带命名空间 hb.research
 *   - routes[].path 非根静态绝对路径
 *   - mount(el, ctx) 渲染进宿主容器，返回清理函数
 *   - 数据一律经 ctx.api（宿主 API 封装，同源自带登录态），不 import 宿主内部模块
 *   - 布局关键样式用内联样式；主题色用宿主 CSS 变量
 *
 * 不使用 React：模板自带 React 是为了方便写 JSX，本页用原生 DOM 即可，
 * 产物因此没有构建步骤、没有 node_modules 依赖，可直接上传。
 */

const S = {
  page: { padding: '20px 24px', fontFamily: 'inherit', minHeight: '100%' },
  h1: { fontSize: 18, fontWeight: 600, margin: '0 0 4px' },
  sub: { fontSize: 12, opacity: 0.6, margin: '0 0 16px' },
  tabs: { display: 'flex', gap: 4, marginBottom: 16, borderBottom: '1px solid rgba(125,125,125,0.22)' },
  card: { padding: '14px 16px', borderRadius: 12, border: '1px solid rgba(125,125,125,0.22)', background: 'rgba(125,125,125,0.05)', marginBottom: 12 },
  row: { display: 'flex', flexWrap: 'wrap', gap: 20, marginBottom: 8 },
  kv: { display: 'flex', flexDirection: 'column', minWidth: 92 },
  k: { fontSize: 11, opacity: 0.6 },
  v: { fontSize: 16, fontWeight: 600, fontVariantNumeric: 'tabular-nums' },
  err: { padding: '10px 14px', borderRadius: 10, background: 'rgba(220,38,38,0.10)', border: '1px solid rgba(220,38,38,0.35)', fontSize: 13 },
  note: { fontSize: 12, opacity: 0.65, lineHeight: 1.7 },
  input: { height: 32, padding: '0 10px', borderRadius: 8, border: '1px solid rgba(125,125,125,0.35)', background: 'transparent', color: 'inherit', fontSize: 13 },
}

function tabBtn(active) {
  const b = document.createElement('button')
  b.style.cssText = [
    'height:34px', 'padding:0 14px', 'fontSize:13px', 'cursor:pointer',
    'background:none', 'border:none', 'borderBottom:2px solid ' + (active ? 'var(--accent,#3b82f6)' : 'transparent'),
    'color:inherit', 'opacity:' + (active ? '1' : '0.65'),
  ].join(';')
  return b
}

function el(tag, style, text) {
  const n = document.createElement(tag)
  if (style) n.style.cssText = style
  if (text != null) n.textContent = text
  return n
}

function kvBox(k, v) {
  const b = el('div')
  b.style.cssText = 'display:flex;flex-direction:column;min-width:92px'
  b.appendChild(el('span', 'font-size:11px;opacity:0.6', k))
  b.appendChild(el('span', 'font-size:16px;font-weight:600;font-variant-numeric:tabular-nums', v))
  return b
}

function table(headers, rows) {
  const t = document.createElement('table')
  t.style.cssText = 'width:100%;border-collapse:collapse;font-size:12.5px;font-variant-numeric:tabular-nums'
  const thead = document.createElement('thead')
  const trh = document.createElement('tr')
  headers.forEach(h => {
    const th = el('th', 'text-align:left;padding:7px 8px;font-weight:600;opacity:0.7;border-bottom:1px solid rgba(125,125,125,0.25);white-space:nowrap', h)
    trh.appendChild(th)
  })
  thead.appendChild(trh)
  t.appendChild(thead)
  const tb = document.createElement('tbody')
  rows.forEach(r => {
    const tr = document.createElement('tr')
    r.forEach((c, i) => {
      const td = el('td', 'padding:6px 8px;border-bottom:1px solid rgba(125,125,125,0.10)')
      if (i === 0) td.style.textAlign = 'left'
      td.textContent = c == null ? '—' : String(c)
      tr.appendChild(td)
    })
    tb.appendChild(tr)
  })
  t.appendChild(tb)
  return t
}

const fmtPct = (x, d = 2) => (x == null || !isFinite(x)) ? '—' : (x * 100).toFixed(d) + '%'
const fmtNum = (x, d = 2) => (x == null || !isFinite(x)) ? '—' : Number(x).toFixed(d)

/**
 * 宿主 /api/paper/stats 的单位契约（实测，勿按名字猜）：
 *   win_rate     = 55.56   已 是 百 分 数（0-100），不是 0-1 小数
 *   max_drawdown = 2.6     已是百分数，且为正数幅值（表示回撤 2.6%，不是 -2.6%）
 *   avg_holding_days 是自然数天数；profit_loss_ratio / realized_pnl 是绝对值。
 * 因此这两项只能拼 '%'，绝不能过 fmtPct（那会二次乘 100）。
 */
const fmtPctAlready = (x, d = 2) => (x == null || !isFinite(x)) ? '—' : Number(x).toFixed(d) + '%'
const fmtDrawdown = (x, d = 2) => (x == null || !isFinite(x)) ? '—' : '-' + Number(x).toFixed(d) + '%'

function card(title) {
  const c = el('div', 'padding:14px 16px;border-radius:12px;border:1px solid rgba(125,125,125,0.22);background:rgba(125,125,125,0.05);margin-bottom:12px')
  if (title) c.appendChild(el('div', 'font-size:13px;font-weight:600;margin-bottom:10px;opacity:0.85', title))
  return c
}

function errBox(msg) {
  const d = el('div', 'padding:10px 14px;border-radius:10px;background:rgba(220,38,38,0.10);border:1px solid rgba(220,38,38,0.35);font-size:13px')
  d.textContent = msg
  return d
}

// ── Tab 1：因子库 ──────────────────────────────────────────────
async function renderFactorLibrary(host, ctx) {
  const c = card()
  const head = el('div', 'display:flex;gap:8px;align-items:center;margin-bottom:10px;flex-wrap:wrap')
  const inp = el('input')
  inp.placeholder = '按 ID / 名称 / 分组筛选…'
  inp.style.cssText = 'height:32px;padding:0 10px;border-radius:8px;border:1px solid rgba(125,125,125,0.35);background:transparent;color:inherit;font-size:13px;min-width:240px'
  head.appendChild(inp)
  const stat = el('span', 'font-size:12px;opacity:0.6')
  head.appendChild(stat)
  c.appendChild(head)
  const body = el('div')
  c.appendChild(body)
  host.appendChild(c)

  let all = []
  try {
    const r = await ctx.api.factorLibrary('stock')
    all = (r && r.factors) || []
  } catch (e) {
    body.appendChild(errBox('因子库读取失败：' + (e && e.message ? e.message : e)))
    return
  }
  const draw = () => {
    const q = inp.value.trim().toLowerCase()
    const list = q
      ? all.filter(f => [f.id, f.label, f.group].some(x => x && String(x).toLowerCase().includes(q)))
      : all
    stat.textContent = `共 ${all.length} 个因子（含内置+自定义），当前显示 ${list.length}`
    body.innerHTML = ''
    const groups = {}
    list.forEach(f => { const g = f.group || '未分组'; groups[g] = (groups[g] || 0) + 1 })
    const gd = el('div', 'font-size:12px;opacity:0.7;margin-bottom:10px')
    gd.textContent = '分组分布：' + Object.entries(groups).sort((a, b) => b[1] - a[1]).slice(0, 14).map(([g, n]) => `${g} ${n}`).join(' · ')
    body.appendChild(gd)
    body.appendChild(table(
      ['因子 ID', '名称', '分组', '类型', '方向', 'PIT', '版本', '状态'],
      list.slice(0, 300).map(f => [f.id, f.label, f.group, f.kind, f.direction, f.pit ? '是' : '否', f.version, f.status || '—']),
    ))
    if (list.length > 300) body.appendChild(el('div', 'font-size:12px;opacity:0.55;margin-top:8px', `仅显示前 300 条（共 ${list.length}），请用上方筛选缩小范围`))
  }
  inp.addEventListener('input', draw)
  draw()
}

// ── Tab 2：因子 IC ────────────────────────────────────────────
async function renderFactorIC(host, ctx) {
  const c = card('因子 IC 试算（Rank IC / IR / 胜率 / Newey-West t 值）')
  const head = el('div', 'display:flex;gap:8px;align-items:center;margin-bottom:12px;flex-wrap:wrap')
  const inp = el('input')
  inp.value = 'ts_std(close,20)/close'
  inp.placeholder = '因子公式（DSL）'
  inp.style.cssText = 'height:32px;padding:0 10px;border-radius:8px;border:1px solid rgba(125,125,125,0.35);background:transparent;color:inherit;font-size:13px;min-width:300px;flex:1'
  const days = el('input')
  days.value = '60'
  days.style.cssText = 'width:70px;height:32px;padding:0 10px;border-radius:8px;border:1px solid rgba(125,125,125,0.35);background:transparent;color:inherit;font-size:13px'
  const btn = el('button', 'height:32px;padding:0 14px;border-radius:8px;border:none;background:var(--accent,#3b82f6);color:#fff;font-size:13px;cursor:pointer', '计算')
  head.appendChild(inp); head.appendChild(el('span', 'font-size:12px;opacity:0.6', '窗口')); head.appendChild(days); head.appendChild(btn)
  c.appendChild(head)
  const body = el('div')
  c.appendChild(body)
  c.appendChild(el('div', 'font-size:11.5px;opacity:0.55;margin-top:10px;line-height:1.7',
    '口径：宿主 /api/factors/trial。ic_mean 为截面 Pearson（对 rank 后的值等价于 Rank IC 的 Pearson 口径）；IR = ic_mean/ic_std；t 为 Newey-West 调整。此处只做只读试算，不写因子库。'))
  host.appendChild(c)

  const run = async () => {
    body.innerHTML = ''
    body.appendChild(el('div', 'font-size:12.5px;opacity:0.65', '计算中…'))
    try {
      const r = await ctx.api.factorTrial({ formula: inp.value, asset_type: 'stock', days: Number(days.value) || 60 })
      body.innerHTML = ''
      if (!r || r.ok === false) {
        body.appendChild(errBox('试算失败：' + JSON.stringify(r).slice(0, 400)))
        return
      }
      const row = el('div', 'display:flex;flex-wrap:wrap;gap:22px;margin-bottom:14px')
      row.appendChild(kvBox('IC 均值', fmtNum(r.ic_mean, 4)))
      row.appendChild(kvBox('IC 标准差', fmtNum(r.ic_std, 4)))
      row.appendChild(kvBox('IR', fmtNum(r.ir, 3)))
      row.appendChild(kvBox('IC 胜率', fmtPct(r.ic_win_rate, 1)))
      row.appendChild(kvBox('NW t 值', fmtNum(r.t_newey_west, 2)))
      row.appendChild(kvBox('有效日数', r.n_dates))
      row.appendChild(kvBox('空值率', fmtPct(r.null_ratio, 1)))
      body.appendChild(row)
      const series = r.ic_series || []
      body.appendChild(table(['日期', 'IC', '样本数'],
        series.slice(-60).reverse().map(s => [s.date, fmtNum(s.ic, 4), s.n_symbols])))
    } catch (e) {
      body.innerHTML = ''
      body.appendChild(errBox('试算失败：' + (e && e.message ? e.message : e)))
    }
  }
  btn.addEventListener('click', run)
}

// ── Tab 3：策略候选 ───────────────────────────────────────────
async function renderCandidates(host, ctx) {
  const c = card('策略候选（宿主 screener 缓存结果）')
  const body = el('div')
  c.appendChild(body)
  c.appendChild(el('div', 'font-size:11.5px;opacity:0.55;margin-top:10px;line-height:1.7',
    '数据来自宿主 /api/screener/cached-summary（只读缓存）。若为空，说明尚未在宿主「选股」页跑过任何 preset——本页不触发计算，避免重复占用引擎。'))
  host.appendChild(c)
  try {
    const r = await ctx.api.screenerCachedSummary()
    const results = (r && r.results) || {}
    const ids = Object.keys(results)
    if (!ids.length) {
      body.appendChild(el('div', 'font-size:13px;opacity:0.65', '当前无缓存结果（as_of = ' + ((r && r.as_of) || '空') + '）。请在宿主「选股」页运行一次 preset。'))
      return
    }
    body.appendChild(el('div', 'font-size:12px;opacity:0.7;margin-bottom:10px', `缓存日期 as_of = ${r.as_of || '—'}，共 ${ids.length} 个策略有结果`))
    ids.slice(0, 20).forEach(id => {
      const arr = Array.isArray(results[id]) ? results[id] : []
      const sub = card(`${id}　（${arr.length} 只）`)
      sub.appendChild(table(['排名', '代码', '名称', '分数', '收盘价'],
        arr.slice(0, 30).map((x, i) => [
          i + 1, x.symbol || x.code, x.name,
          fmtNum(x.score ?? x.entry_score, 3), fmtNum(x.close, 2),
        ])))
      body.appendChild(sub)
    })
  } catch (e) {
    body.appendChild(errBox('策略候选读取失败：' + (e && e.message ? e.message : e)))
  }
}

// ── Tab 4：回测指标 ───────────────────────────────────────────
async function renderBacktest(host, ctx) {
  const c = card('回测记录（宿主 backtest_runs）')
  const body = el('div')
  c.appendChild(body)
  c.appendChild(el('div', 'font-size:11.5px;opacity:0.55;margin-top:10px;line-height:1.7',
    '只读宿主已落盘的回测记录。本页不发起新回测——回测属计算型操作，必须在宿主「回测」页显式发起，避免监控脚本或页面刷新误触重算。'))
  host.appendChild(c)
  const tries = [
    () => ctx.api.backtestRuns && ctx.api.backtestRuns(20),
    () => ctx.api.backtestHistory && ctx.api.backtestHistory(20),
  ]
  for (const t of tries) {
    try {
      const r = await t()
      const items = (r && (r.items || r.runs || r)) || []
      if (!Array.isArray(items) || !items.length) continue
      body.appendChild(table(['策略', '区间', '年化', 'MDD', 'Sharpe', 'Calmar', '成交笔数'],
        items.slice(0, 30).map(x => {
          const s = x.stats || x.result_summary || x
          return [x.strategy_id || x.id || '—',
            `${(x.start || x.config?.start || '—')} ~ ${(x.end || x.config?.end || '—')}`,
            fmtPct(s.ann_return ?? s.annual_return), fmtPct(s.max_drawdown), fmtNum(s.sharpe, 3),
            fmtNum(s.calmar, 3), s.n_trades ?? s.trades ?? '—']
        })))
      return
    } catch { /* 换下一个候选方法 */ }
  }
  body.appendChild(el('div', 'font-size:13px;opacity:0.65',
    '未取到回测记录（宿主 api 封装未暴露该端点，或暂无记录）。这是覆盖局限，已记入验收包第 12 节。'))
}

// ── Tab 5：模拟账户 ───────────────────────────────────────────
async function renderPaper(host, ctx) {
  const wrap = el('div')
  host.appendChild(wrap)
  let accounts = []
  try {
    const r = await ctx.api.paperAccounts()
    accounts = (r && r.accounts) || []
  } catch (e) {
    wrap.appendChild(errBox('账户列表读取失败：' + (e && e.message ? e.message : e)))
    return
  }
  if (!accounts.length) {
    wrap.appendChild(el('div', 'font-size:13px;opacity:0.65', '尚无模拟账户。'))
    return
  }
  const pick = card('选择账户')
  const sel = document.createElement('select')
  sel.style.cssText = 'height:32px;padding:0 10px;border-radius:8px;border:1px solid rgba(125,125,125,0.35);background:transparent;color:inherit;font-size:13px'
  accounts.forEach(a => {
    const o = document.createElement('option')
    o.value = a.id || a.account_id
    o.textContent = `${a.name || a.id}（${a.id || a.account_id}）`
    sel.appendChild(o)
  })
  pick.appendChild(sel)
  wrap.appendChild(pick)
  const out = el('div')
  wrap.appendChild(out)

  const draw = async () => {
    const acc = sel.value
    out.innerHTML = ''
    const ov = card('账户概览')
    out.appendChild(ov)
    try {
      const o = await ctx.api.paperOverview(acc)
      const row = el('div', 'display:flex;flex-wrap:wrap;gap:22px')
      row.appendChild(kvBox('总资产', fmtNum(o.total, 2)))
      row.appendChild(kvBox('现金', fmtNum(o.cash, 2)))
      row.appendChild(kvBox('持仓市值', fmtNum(o.market_value, 2)))
      row.appendChild(kvBox('累计盈亏', fmtNum(o.total_pnl, 2)))
      row.appendChild(kvBox('初始资金', fmtNum(o.initial_cash, 2)))
      row.appendChild(kvBox('持仓数', (o.holdings || []).length))
      ov.appendChild(row)
      if ((o.holdings || []).length) {
        const hc = card('持仓')
        hc.appendChild(table(['代码', '数量', '成本', '现价', '市值', '盈亏'],
          o.holdings.map(h => [h.symbol, h.qty, fmtNum(h.cost_price ?? h.avg_cost, 3),
            fmtNum(h.price ?? h.last_price, 2), fmtNum(h.market_value, 2), fmtNum(h.pnl, 2)])))
        out.appendChild(hc)
      }
    } catch (e) { ov.appendChild(errBox('概览读取失败：' + (e && e.message ? e.message : e))) }

    try {
      const st = await ctx.api.paperStats(acc)
      const sc = card('统计')
      const row = el('div', 'display:flex;flex-wrap:wrap;gap:22px')
      row.appendChild(kvBox('回合数', st.rounds))
      row.appendChild(kvBox('胜率', fmtPctAlready(st.win_rate, 2)))
      row.appendChild(kvBox('盈亏比', fmtNum(st.profit_loss_ratio, 2)))
      row.appendChild(kvBox('平均持有', fmtNum(st.avg_holding_days, 1) + ' 天'))
      row.appendChild(kvBox('已实现盈亏', fmtNum(st.realized_pnl, 2)))
      row.appendChild(kvBox('最大回撤', fmtDrawdown(st.max_drawdown, 2)))
      sc.appendChild(row)
      out.appendChild(sc)
    } catch { /* 统计非必需 */ }

    try {
      const nv = await ctx.api.paperNav(acc)
      const arr = (nv && nv.nav) || []
      if (arr.length) {
        const nc = card(`净值曲线数据（${arr.length} 个交易日）`)
        const first = arr[0], last = arr[arr.length - 1]
        const ret = first.nav ? (last.nav / first.nav - 1) : null
        const brow = el('div', 'display:flex;flex-wrap:wrap;gap:22px;margin-bottom:10px')
        brow.appendChild(kvBox('首日', first.date))
        brow.appendChild(kvBox('末日', last.date))
        brow.appendChild(kvBox('区间收益', fmtPct(ret)))
        brow.appendChild(kvBox('末日净值', fmtNum(last.nav, 2)))
        nc.appendChild(brow)
        nc.appendChild(table(['日期', '现金', '持仓市值', '净值', '基准'],
          arr.slice(-40).reverse().map(x => [x.date, fmtNum(x.cash, 2), fmtNum(x.mv, 2), fmtNum(x.nav, 2), fmtNum(x.benchmark_close, 2)])))
        out.appendChild(nc)
      }
    } catch { /* 净值非必需 */ }

    try {
      const od = await ctx.api.paperOrders(undefined, acc)
      const arr = (od && od.orders) || []
      const oc = card(`委托（${arr.length}）`)
      if (!arr.length) oc.appendChild(el('div', 'font-size:13px;opacity:0.65', '无委托记录'))
      else oc.appendChild(table(['时间', '代码', '方向', '数量', '类型', '状态', '成交价'],
        arr.slice(0, 40).map(o => [o.created_at, o.symbol, o.side === 'buy' ? '买' : '卖', o.qty,
          o.order_type, o.status, fmtNum(o.fill_price, 3)])))
      out.appendChild(oc)
    } catch { /* 委托非必需 */ }

    try {
      const tr = await ctx.api.paperTrades(acc)
      const arr = (tr && tr.fills) || []
      const tc = card(`成交（${arr.length}）`)
      if (!arr.length) tc.appendChild(el('div', 'font-size:13px;opacity:0.65', '无成交记录'))
      else tc.appendChild(table(['日期', '代码', '方向', '数量', '价格', '费用'],
        arr.slice(0, 40).map(f => [f.date, f.symbol, f.side === 'buy' ? '买' : '卖', f.qty,
          fmtNum(f.price, 3), fmtNum(f.fees, 2)])))
      out.appendChild(tc)
    } catch { /* 成交非必需 */ }
  }
  sel.addEventListener('change', draw)
  draw()
}

// ── 页面主体 ─────────────────────────────────────────────────
function buildPage(host, ctx) {
  const TABS = [
    { key: 'lib', label: '因子库', render: renderFactorLibrary },
    { key: 'ic', label: '因子 IC', render: renderFactorIC },
    { key: 'cand', label: '策略候选', render: renderCandidates },
    { key: 'bt', label: '回测指标', render: renderBacktest },
    { key: 'paper', label: '模拟账户', render: renderPaper },
  ]
  let active = 'lib'
  const root = el('div')
  root.style.cssText = 'padding:20px 24px;font-family:inherit;min-height:100%'
  host.appendChild(root)

  const h1 = el('h1', 'font-size:18px;font-weight:600;margin:0 0 4px', '研究线数据面板')
  const sub = el('p', 'font-size:12px;opacity:0.6;margin:0 0 16px',
    'hb.research · Page Pack v1 · 数据全部经宿主 API 读取，本页不发起任何计算型操作')
  root.appendChild(h1)
  root.appendChild(sub)

  const tabs = el('div', 'display:flex;gap:4px;margin-bottom:16px;border-bottom:1px solid rgba(125,125,125,0.22)')
  root.appendChild(tabs)
  const panel = el('div')
  root.appendChild(panel)

  const btns = {}
  const draw = async () => {
    Object.entries(btns).forEach(([k, b]) => {
      const on = k === active
      b.style.borderBottom = '2px solid ' + (on ? 'var(--accent,#3b82f6)' : 'transparent')
      b.style.opacity = on ? '1' : '0.65'
    })
    panel.innerHTML = ''
    const t = TABS.find(x => x.key === active)
    if (t) await t.render(panel, ctx)
  }
  TABS.forEach(t => {
    const b = document.createElement('button')
    b.textContent = t.label
    b.style.cssText = 'height:34px;padding:0 14px;font-size:13px;cursor:pointer;background:none;border:none;border-bottom:2px solid transparent;color:inherit'
    b.addEventListener('click', () => { active = t.key; draw() })
    btns[t.key] = b
    tabs.appendChild(b)
  })
  draw()

  return () => { host.innerHTML = '' }
}

const extension = {
  id: 'hb.research',
  apiVersion: 1,
  routes: [{
    id: 'hb-research',
    path: '/hb-research',
    mount: (hostEl, ctx) => buildPage(hostEl, ctx),
  }],
  navigation: [
    { id: 'hb-research-nav', routeId: 'hb-research', label: '研究线数据', icon: 'BarChart3' },
  ],
}

export default extension
