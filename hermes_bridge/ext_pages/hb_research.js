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
// fmtDrawdown 是为 /api/paper/stats 的「正数幅值百分数」写的（那里 max_drawdown=2.6 表示 2.6%）。
// 扩展表里 oos_mdd / max_drawdown 是**负的小数**（-0.0567 表示 -5.67%）。用 fmtDrawdown 会
// 变成 '--5.67%'。这里单独给一个小数口径的格式器，避免二次拼符号。
const fmtSignedPctFrac = (x, d = 2) => (x == null || !isFinite(x)) ? '—' : (Number(x) * 100).toFixed(d) + '%'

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

  // ── 因子值快照（最新交易日）──────────────────────────────────
  // 宿主没有「按股票×日期读原始因子值」的端点（/api/factors/trial 只算 IC 不回值，
  // /api/backtest/factor/columns 只给列定义）。数据由适配层发布为扩展表
  // hb_factor_values（一行 = 一只股票，列 = 全部因子），此处按单因子排序展示两端。
  const vc = card('因子值快照（最新交易日，按单因子排序）')
  const vhead = el('div', 'display:flex;gap:8px;align-items:center;margin-bottom:10px;flex-wrap:wrap')
  const vsel = el('select')
  vsel.style.cssText = 'height:30px;padding:0 8px;border-radius:8px;border:1px solid rgba(125,125,125,0.35);background:transparent;color:inherit;font-size:12.5px;min-width:220px'
  const vstat = el('span', 'font-size:12px;opacity:0.65')
  vhead.appendChild(el('span', 'font-size:12px;opacity:0.6', '因子'))
  vhead.appendChild(vsel)
  vhead.appendChild(vstat)
  vc.appendChild(vhead)
  const vbody = el('div')
  vc.appendChild(vbody)
  vc.appendChild(el('div', 'font-size:11.5px;opacity:0.55;margin-top:10px;line-height:1.7',
    '数据来自扩展表 hb_factor_values（factor_values 面板最新交易日的只读快照，' +
    '一行 = 一只股票 × 全部因子列，未重算）。表内 data_date 是数据截止日，' +
    '与快照写入时间不同。'))
  host.appendChild(vc)

  const loadV = async () => {
    const f = vsel.value
    vbody.innerHTML = ''
    if (!f) return
    vbody.appendChild(el('div', 'font-size:12.5px;opacity:0.65', '加载中…'))
    try {
      // 只请求需要的列：全表 545 列 × 799 行会拖慢页面，且大部分列此处用不到
      const rows = await ctx.api.extDataRows('hb_factor_values',
        { limit: 2000, columns: ['symbol', 'name', 'close', f, 'data_date'] })
      const list = (rows && rows.rows) || []
      vbody.innerHTML = ''
      if (!list.length) {
        vbody.appendChild(el('div', 'font-size:13px;opacity:0.65', '扩展表 hb_factor_values 为空（未发布？）。'))
        return
      }
      const dd = list[0].data_date || '—'
      const valid = list.filter(x => x[f] != null && isFinite(x[f]))
        .sort((a, b) => b[f] - a[f])
      vstat.textContent = `数据截止 ${dd} · 共 ${list.length} 只 · 该因子非空 ${valid.length} 只`
      if (!valid.length) {
        vbody.appendChild(el('div', 'font-size:13px;opacity:0.65', `因子 ${f} 在本快照中全为空`))
        return
      }
      const fmt = (v) => Math.abs(v) >= 1000 || (Math.abs(v) < 1e-3 && v !== 0) ? v.toExponential(3) : fmtNum(v, 4)
      const pick = (arr) => arr.slice(0, 20).map(x => [x.symbol, x.name || '—', fmtNum(x.close, 2), fmt(x[f])])
      vbody.appendChild(el('div', 'font-size:12.5px;font-weight:600;margin:6px 0 6px', `最高 20（${f} 降序）`))
      vbody.appendChild(table(['代码', '名称', '收盘', f], pick(valid)))
      vbody.appendChild(el('div', 'font-size:12.5px;font-weight:600;margin:14px 0 6px', `最低 20（${f} 升序）`))
      vbody.appendChild(table(['代码', '名称', '收盘', f], pick(valid.slice().reverse())))
    } catch (e) {
      vbody.innerHTML = ''
      vbody.appendChild(errBox('因子值读取失败：' + (e && e.message ? e.message : e)))
    }
  }
  try {
    const meta = await ctx.api.extDataRows('hb_factor_values', { limit: 1, columns: ['symbol'] })
    const names = ((meta && meta.fields) || []).map(x => x.name)
      .filter(n => n !== 'symbol' && n !== 'name' && n !== 'data_date')
    names.forEach(n => {
      const o = el('option', null, n)
      o.value = n
      vsel.appendChild(o)
    })
    const prefer = 'uf_acad_l_ami'
    if (names.includes(prefer)) vsel.value = prefer
  } catch (e) {
    vbody.appendChild(errBox('因子值列清单读取失败：' + (e && e.message ? e.message : e)))
  }
  vsel.addEventListener('change', loadV)
  loadV()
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

  // ── 分组收益（来自因子评估快照 hb_factor_eval）──────────────────
  // 为什么要单独一块：/api/factors/trial 只返回 IC 序列，不给分组收益；
  // 分组收益原本在 out/factor_eval_v1.parquet 里，前端取不到。
  const gc = card('分组收益（因子评估快照：g1/g3/g5 年化 + 组间单调性）')
  const gbody = el('div')
  gc.appendChild(gbody)
  const wsel = el('select')
  wsel.style.cssText = 'height:30px;padding:0 8px;border-radius:8px;border:1px solid rgba(125,125,125,0.35);background:transparent;color:inherit;font-size:12.5px'
  ;['train_2020_2024', 'oos_2025_2026', 'holdout_2026'].forEach(w => {
    const o = el('option', null, w)
    o.value = w
    wsel.appendChild(o)
  })
  gc.insertBefore(wsel, gbody)
  gc.appendChild(el('div', 'font-size:11.5px;opacity:0.55;margin-top:10px;line-height:1.7',
    '数据来自扩展表 hb_factor_eval（762 因子 × 3 窗口 = 2286 行，只读）。' +
    'g1/g3/g5 = 第 1/3/5 分位组年化收益（小数 → 百分比）；group_monotonic = 5 组收益与组序的秩相关；' +
    'eval_version / 口径见 factor_eval v1。'))
  host.appendChild(gc)

  const loadG = async () => {
    gbody.innerHTML = ''
    gbody.appendChild(el('div', 'font-size:12.5px;opacity:0.65', '加载中…'))
    try {
      const rows = await extRows(ctx, 'hb_factor_eval')
      const w = wsel.value
      const list = rows.filter(x => x.window === w)
        .sort((a, b) => Math.abs(b.rank_ic_mean ?? 0) - Math.abs(a.rank_ic_mean ?? 0))
      gbody.innerHTML = ''
      if (!list.length) {
        gbody.appendChild(el('div', 'font-size:13px;opacity:0.65', `窗口 ${w} 无数据`))
        return
      }
      gbody.appendChild(el('div', 'font-size:12px;opacity:0.7;margin-bottom:10px',
        `窗口 ${w}：${list.length} 个因子，按 |Rank IC| 降序（展示前 60）。`))
      gbody.appendChild(table(
        ['因子', 'Rank IC', 'IC_IR', 'g1 年化', 'g3 年化', 'g5 年化', '单调性', '多空均值', '多空 t', '覆盖度'],
        list.slice(0, 60).map(x => [
          x.factor || x.symbol, fmtNum(x.rank_ic_mean, 4), fmtNum(x.rank_ic_ir, 3),
          fmtPct(x.g1_ann, 2), fmtPct(x.g3_ann, 2), fmtPct(x.g5_ann, 2),
          fmtNum(x.group_monotonic, 2), fmtPct(x.ls_mean, 2), fmtNum(x.ls_t, 2),
          fmtPct(x.cover_rate, 1),
        ])))
    } catch (e) {
      gbody.innerHTML = ''
      gbody.appendChild(errBox('分组收益读取失败：' + (e && e.message ? e.message : e)))
    }
  }
  wsel.addEventListener('change', loadG)
  loadG()
}

// ── Tab 3：策略候选 ───────────────────────────────────────────
// 数据来源说明（踩过的坑，写在这里避免以后又「调不存在的方法」）：
//   宿主 ctx.api 并没有 backtestRuns / backtestHistory 这两个方法；
//   screenerCachedSummary() 存在但通常是空缓存。
//   本页改为读适配层发布的只读快照表 hb_candidates（见 hermes_bridge/scripts/r53_publish_eval_tables.py）。
async function extRows(ctx, id, limit) {
  if (!ctx.api.extDataRows) throw new Error('宿主 ctx.api 未暴露 extDataRows，无法读取扩展表')
  const r = await ctx.api.extDataRows(id, { limit: limit || 20000 })
  return (r && r.rows) || []
}

async function renderCandidates(host, ctx) {
  const c = card('策略候选（含多重比较校正，只读快照）')
  const body = el('div')
  c.appendChild(body)
  c.appendChild(el('div', 'font-size:11.5px;opacity:0.55;margin-top:10px;line-height:1.7',
    '数据来自扩展表 hb_candidates（R52 搜索日志快照，120 条候选）。本页只读，不发起任何计算。' +
    '注意：这是研究产物，不代表已部署；p 值有 vs_base 与 vs_C20 两种基线口径，混用已在验收包披露。'))
  host.appendChild(c)
  try {
    const rows = await extRows(ctx, 'hb_candidates')
    if (!rows.length) {
      body.appendChild(el('div', 'font-size:13px;opacity:0.65', '扩展表 hb_candidates 为空（未发布？）。'))
      return
    }
    const sorted = rows.slice().sort((a, b) => (b.oos_calmar ?? -1e9) - (a.oos_calmar ?? -1e9))
    body.appendChild(el('div', 'font-size:12px;opacity:0.7;margin-bottom:10px',
      `共 ${rows.length} 条候选，按样本外 Calmar 降序；目标 Calmar = 13.30（基线 1.3297 × 10）`))
    body.appendChild(table(
      ['轮次', '候选', '样本外区间', 'Calmar', 'CAGR', 'Sharpe', 'MDD', '最差相位Calmar', 'p(vs_base)', 'p(vs_C20)'],
      sorted.slice(0, 60).map(x => [
        x.round, x.name,
        `${x.oos_start || '—'}~${x.oos_end || '—'}`,
        fmtNum(x.oos_calmar, 3), fmtPct(x.oos_cagr, 2), fmtNum(x.oos_sharpe, 3),
        fmtSignedPctFrac(x.oos_mdd), fmtNum(x.oos_calmar_min, 3),
        fmtNum(x.p_vs_base, 4), fmtNum(x.p_vs_c20, 4),
      ])))
  } catch (e) {
    body.appendChild(errBox('策略候选读取失败：' + (e && e.message ? e.message : e)))
  }
}

// ── Tab 4：回测指标 ───────────────────────────────────────────
// 数据来源：扩展表 hb_backtest_runs（data/backtest_runs/*.json 的只读快照，149 条）。
// 为什么不调 ctx.api：宿主 ctx.api **没有** backtestRuns / backtestHistory 方法
// （旧版本调用它们 → 永远取不到数据，是调用错误而非宿主缺端点）；
// 宿主也未提供「列出回测记录」的端点（backend 只写 data/backtest_runs，不读）。
async function renderBacktest(host, ctx) {
  const c = card('回测记录（只读快照，含年化/MDD/Sharpe/成交笔数）')
  const body = el('div')
  c.appendChild(body)
  c.appendChild(el('div', 'font-size:11.5px;opacity:0.55;margin-top:10px;line-height:1.7',
    '只读宿主已落盘的回测记录快照（扩展表 hb_backtest_runs）。本页不发起新回测——回测属计算型操作，' +
    '必须在宿主「回测」页显式发起，避免监控脚本或页面刷新误触重算。'))
  host.appendChild(c)
  try {
    const rows = await extRows(ctx, 'hb_backtest_runs')
    if (!rows.length) {
      body.appendChild(el('div', 'font-size:13px;opacity:0.65',
        '扩展表 hb_backtest_runs 为空（未发布？或宿主尚无回测记录）。'))
      return
    }
    const sorted = rows.slice().sort((a, b) => String(b.created_at || '').localeCompare(String(a.created_at || '')))
    body.appendChild(el('div', 'font-size:12px;opacity:0.7;margin-bottom:10px',
      `共 ${rows.length} 条记录，按记录时间降序（展示最近 60 条）`))
    body.appendChild(table(['run_id', '策略', '区间', '年化', 'MDD', 'Sharpe', '成交笔数', '累计', '胜率'],
      sorted.slice(0, 60).map(x => [
        String(x.symbol || '').slice(0, 12),
        x.strategy || '—',
        `${x.start || '—'}~${x.end || '—'}`,
        fmtPct(x.annual_return, 2), fmtSignedPctFrac(x.max_drawdown),
        fmtNum(x.sharpe, 3), x.n_trades ?? '—',
        fmtPct(x.total_return, 1), fmtPct(x.win_rate, 1),
      ])))
  } catch (e) {
    body.appendChild(errBox('回测记录读取失败：' + (e && e.message ? e.message : e)))
  }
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
