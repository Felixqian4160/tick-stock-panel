import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Info, Table2, TrendingUp } from 'lucide-react'
import { PageHeader } from '@/components/PageHeader'
import { cn } from '@/lib/cn'
// Page Pack 本地 fetch helper：TSP 核心 @/lib/api 没有导出通用 GET helper，
// 适配层不改核心文件，直接用相对路径 fetch（同源）。
async function apiGetJson<T>(path: string): Promise<T> {
  const res = await fetch(path)
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
  return (await res.json()) as T
}

const API = '/api/custom/factor-matrix'
const LBS = [
  { value: 3, label: '3 月回看' },
  { value: 6, label: '6 月回看' },
  { value: 9, label: '9 月回看' },
  { value: 12, label: '12 月回看' },
]

interface FactorMeta {
  id: string
  coverage: number
  mean: number
  std: number
}
interface LibMeta {
  year: string
  lb: number
  n_factors: number
  rows: number
  symbols: number
  date_min: string | null
  date_max: string | null
  factors?: FactorMeta[]
}
interface MetaFile {
  libs: Record<string, LibMeta>
}
interface ValueRow {
  symbol: string
  date: string
  [factor: string]: string | number
}

function pct(v: number): string {
  return `${(v * 100).toFixed(1)}%`
}

function fmtNum(v: number | null | undefined): string {
  if (v == null || Number.isNaN(v)) return '-'
  return Number(v).toLocaleString('zh-CN', { maximumFractionDigits: 4 })
}

export function FactorMatrix() {
  const [year, setYear] = useState('2025')
  const [lb, setLb] = useState(12)
  const [factor, setFactor] = useState<string>('uf_gtja_150')
  const [symbol, setSymbol] = useState('000001.SZ')
  const [limit, setLimit] = useState(60)
  const [query, setQuery] = useState('')
  const [showMeta, setShowMeta] = useState(false)

  const metaQ = useQuery({
    queryKey: ['factor-matrix-meta'],
    queryFn: () => apiGetJson<MetaFile>(`${API}/meta`),
    staleTime: 10 * 60_000,
  })

  const libs = metaQ.data?.libs ?? {}
  const years = useMemo(() => {
    const s = new Set<string>()
    for (const k of Object.keys(libs)) s.add(k.split('/')[0])
    return Array.from(s).sort((a, b) => Number(a) - Number(b)).reverse()
  }, [libs])

  const libKey = `${year}/lb${lb}`
  const lib: LibMeta | undefined = libs[libKey]
  const factors: FactorMeta[] = useMemo(() => (lib?.factors ?? []).slice().sort((a, b) => b.coverage - a.coverage), [lib])

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    if (!q) return factors
    return factors.filter(f => f.id.toLowerCase().includes(q))
  }, [factors, query])

  const valuesQ = useQuery({
    queryKey: ['factor-matrix-values', year, lb, factor, symbol, limit],
    queryFn: () => apiGetJson<{ columns: string[]; rows: number; data: ValueRow[] }>(
      `${API}/values?year=${year}&lb=${lb}&factors=${encodeURIComponent(factor)}&symbol=${encodeURIComponent(symbol)}&limit=${limit}`,
    ),
    enabled: !!factor && !!symbol,
    staleTime: 60_000,
  })

  const rows = valuesQ.data?.data ?? []

  return (
    <div className="flex h-full flex-col">
      <PageHeader
        title="因子矩阵"
        subtitle={`${year} / ${lb} 月回看 · ${lib?.n_factors ?? '-'} 因子 · ${lib?.symbols ?? '-'} 股票`}
        right={
          <button
            type="button"
            onClick={() => setShowMeta(v => !v)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-muted/30 px-3 py-1.5 text-xs text-muted hover:bg-muted/10"
          >
            <Info className="h-3.5 w-3.5" /> 构建信息
          </button>
        }
      />
      <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4">
        <div className="mx-auto max-w-7xl space-y-4">
          {/* 参数行 */}
          <div className="flex flex-wrap items-center gap-4 rounded-lg border border-muted/20 bg-panel px-4 py-3">
            <label className="flex items-center gap-2 text-xs text-muted">
              年份
              <select
                className="rounded-md border border-muted/30 bg-base px-2 py-1.5 text-sm text-foreground"
                value={year}
                onChange={e => setYear(e.target.value)}
              >
                {years.map(y => <option key={y} value={y}>{y}</option>)}
              </select>
            </label>
            <div className="flex items-center gap-1 rounded-md border border-muted/30 bg-base p-0.5">
              {LBS.map(l => (
                <button
                  key={l.value}
                  type="button"
                  onClick={() => setLb(l.value)}
                  className={cn(
                    'rounded-md px-3 py-1.5 text-xs font-medium transition',
                    lb === l.value ? 'bg-accent text-on-accent' : 'text-muted hover:bg-muted/10',
                  )}
                >
                  {l.label}
                </button>
              ))}
            </div>
            <div className="flex items-center gap-3 text-xs text-muted">
              <input
                value={symbol}
                onChange={e => setSymbol(e.target.value)}
                placeholder="股票代码 000001.SZ"
                className="w-36 rounded-md border border-muted/30 bg-base px-2 py-1.5 text-sm text-foreground"
              />
              <input
                type="number"
                min={10}
                max={500}
                value={limit}
                onChange={e => setLimit(Number(e.target.value))}
                className="w-24 rounded-md border border-muted/30 bg-base px-2 py-1.5 text-sm text-foreground"
              />
              <span>行数上限</span>
            </div>
          </div>

          {/* 构建信息 */}
          {showMeta && lib && (
            <div className="rounded-lg border border-muted/20 bg-panel px-4 py-3 text-xs text-muted">
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                <div><span className="text-foreground">{lib.n_factors}</span> 因子</div>
                <div><span className="text-foreground">{lib.symbols}</span> 股票</div>
                <div><span className="text-foreground">{lib.rows.toLocaleString()}</span> 行</div>
                <div>{lib.date_min ?? '-'} ~ {lib.date_max ?? '-'}</div>
              </div>
              <p className="mt-2 text-muted/80">
                数据源: data/research/factor_matrix_lb/{year}/lb{lb}.parquet ·
                因子值 = 原始因子日值经 {lb} 个月滚动均值(容忍 30% 窗口缺失) · 468 个可算因子
              </p>
            </div>
          )}

          {/* 因子列表 */}
          <div className="rounded-lg border border-muted/20 bg-panel">
            <div className="flex items-center gap-2 border-b border-muted/20 px-4 py-2.5">
              <Table2 className="h-4 w-4 text-muted" />
              <span className="text-sm font-medium">因子列表</span>
              <input
                value={query}
                onChange={e => setQuery(e.target.value)}
                placeholder="搜索因子..."
                className="ml-auto w-48 rounded-md border border-muted/30 bg-base px-2 py-1 text-xs"
              />
            </div>
            <div className="max-h-64 overflow-y-auto">
              <table className="w-full text-xs">
                <thead className="sticky top-0 bg-panel">
                  <tr className="text-left text-muted">
                    <th className="px-4 py-2 font-medium">因子</th>
                    <th className="px-3 py-2 font-medium">覆盖</th>
                    <th className="px-3 py-2 font-medium">均值</th>
                    <th className="px-3 py-2 font-medium">标准差</th>
                    <th className="px-3 py-2 font-medium">选择</th>
                  </tr>
                </thead>
                <tbody>
                  {filtered.slice(0, 200).map(f => (
                    <tr key={f.id} className={cn(
                      'border-t border-muted/10',
                      factor === f.id && 'bg-accent/10',
                    )}>
                      <td className="px-4 py-1.5 font-mono text-[11px]">{f.id}</td>
                      <td className="px-3 py-1.5">{pct(f.coverage)}</td>
                      <td className="px-3 py-1.5">{fmtNum(f.mean)}</td>
                      <td className="px-3 py-1.5">{fmtNum(f.std)}</td>
                      <td className="px-3 py-1.5">
                        <button
                          type="button"
                          onClick={() => setFactor(f.id)}
                          className="rounded-md border border-muted/30 px-2 py-0.5 text-[11px] hover:bg-muted/10"
                        >
                          查看
                        </button>
                      </td>
                    </tr>
                  ))}
                  {filtered.length === 0 && (
                    <tr><td colSpan={5} className="px-4 py-6 text-center text-muted">无匹配因子</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* 因子值曲线 */}
          <div className="rounded-lg border border-muted/20 bg-panel">
            <div className="flex items-center gap-2 border-b border-muted/20 px-4 py-2.5">
              <TrendingUp className="h-4 w-4 text-muted" />
              <span className="text-sm font-medium">
                因子值 · {factor} · {symbol} · {lb} 月回看
              </span>
              <span className="ml-auto text-xs text-muted">{valuesQ.status} · {rows.length} 行</span>
            </div>
            {valuesQ.isLoading ? (
              <div className="px-4 py-10 text-center text-sm text-muted">加载中...</div>
            ) : valuesQ.isError ? (
              <div className="px-4 py-10 text-center text-sm text-error">加载失败: {String(valuesQ.error)}</div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-left text-muted">
                      <th className="px-4 py-2 font-medium">日期</th>
                      <th className="px-4 py-2 font-medium">因子值</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.slice().reverse().map((r, i) => (
                      <tr key={`${r.symbol}-${r.date}-${i}`} className="border-t border-muted/10">
                        <td className="px-4 py-1.5 font-mono text-[11px]">{r.date}</td>
                        <td className="px-4 py-1.5 font-mono text-[11px]">{fmtNum(Number(r[factor]))}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}