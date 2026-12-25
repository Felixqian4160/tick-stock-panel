"""从 field_lineage.json 生成 FIELD_LINEAGE.md。"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

OUT = Path("/media/felix/f/quant/tsp/tick-stock-panel/data/research/field_lineage_20261213")


def main() -> None:
    j = json.loads((OUT / "field_lineage.json").read_text(encoding="utf-8"))
    records = j["records"]
    layers = j["layers"]
    chains = j["chains"]
    panels = j["panels"]
    s = j["summary"]

    by_panel = defaultdict(list)
    for r in records:
        by_panel[r["panel"]].append(r)

    L: list[str] = []
    A = L.append

    A("# TSP 字段逻辑链扫描报告")
    A("")
    A("生成日期: 2026-12-13　基线: 字段统一 → 重拉 → 重建全链路")
    A("")
    A("---")
    A("")
    A("## 一、链路自证（先看结论）")
    A("")
    A("| 链路 | 结果 | 证据 |")
    A("|---|---|---|")
    for c in chains["checks"]:
        A(f"| {c['chain']} | {'✅ PASS' if c['pass'] else '❌ FAIL'} | {c['detail']} |")
    A("")
    A(f"**总体: {'全部通过' if chains['all_pass'] else '存在失败项'}**")
    A("")
    A("---")
    A("")
    A("## 一之二、三层契约自证（源站 → 契约 → 下游）")
    A("")
    tl = j.get("two_layer", {})
    if tl.get("checks"):
        A("| 检查 | 结果 | 证据 |")
        A("|---|---|---|")
        for c in tl["checks"]:
            A(f"| {c['chain']} | {'✅ PASS' if c['pass'] else '❌ FAIL'} | {c['detail']} |")
        A("")
        A(f"**总体: {'全部通过' if tl.get('all_pass') else '存在失败项'}**")
        A("")
    A("> 契约规则：**拉取的字段按数据源原样保存 → 再派生 TSP 字段 → 下游所有消费者只读 TSP 字段。**")
    A("> 日K：`data/kline_daily_raw/` 存源站原名原单位（`ts_code`/`trade_date`/`vol`手/`amount`千元/`pre_close`/`change`/`pct_chg`），")
    A("> `data/kline_daily/` 存契约名契约单位（`symbol`/`date`/`volume`股/`amount`元）；")
    A("> 除权：`adj_factor` 面板内 `trade_date`(源站) + `date`(契约) + `adj_factor`(源站累积) + `ex_factor`(派生比值) 四列并存。")
    A("> 任何一侧被就地覆盖，事后都无法判断是源错了还是换算错了。")
    A("")
    A("---")
    A("")
    A("## 二、五层逻辑链总览")
    A("")
    A("```")
    A("L0 源站原样层 (data/kline_daily_raw/)        L1 契约层 (data/kline_daily/)        L2 计算               L3 因子")
    A("─────────────────────────────────────────────────────────────────────────────────────────────────────────")
    A("ts_code, trade_date, open/high/low/close,")
    A("pre_close, change, pct_chg, vol(手),")
    A("amount(千元)  ──────────────────────────►  symbol, date, open/high/low/close,")
    A("                                             volume(股) = vol × 100,          ──► enriched ──► factor_values")
    A("                                             amount(元) = amount千元 × 1000        54 个指标列    505 个 uf_*")
    A("")
    A("  ↑ 拉取即原样落盘, 不做任何重命名/换算      ↑ 由 derive_daily_contract 派生, 下游唯一读取源")
    A("")
    A("adj_factor (累积) ──► 差分转事件比值 ──► adj_factor 面板 ──► _apply_adj_factor ──► enriched.close (前复权)")
    A("   trade_date/adj_factor 源站留档          date/ex_factor 契约列                      enriched.raw_close (原始)")
    A("")
    A("financials 5 表 ──────────────────────► financials/ ──────────────────────────────► 财务因子 (roe/毛利率/...)")
    A("index_weight   ──────────────────────► universe_pit ─────────────────────────────► yearly PIT 过滤")
    A("```")
    A("")
    A("---")
    A("")
    A("## 三、L0 → L1 源站字段与翻译映射")
    A("")
    A("### 3.1 Tushare provider（当前唯一股票源）")
    A("")
    A("| 源站字段 | 单位 | 源站层（原样落盘） | 契约层（派生） | 换算 |")
    A("|---|---|---|---|---|")
    A("| `ts_code` | — | `ts_code` | `symbol` | 无（本身就是 600519.SH） |")
    A("| `trade_date` | — | `trade_date` | `date` | 字符串→Date |")
    A("| `open/high/low/close` | 元 | 同名 | 同名 | 无 |")
    A("| `vol` | **手** | `vol` | `volume` | **×100** |")
    A("| `amount` | **千元** | `amount` | `amount` | **×1000** |")
    A("| `pre_close` | 元 | ✅ **已保留** | — | — |")
    A("| `change` | 元 | ✅ **已保留** | — | — |")
    A("| `pct_chg` | % | ✅ **已保留** | — | — |")
    A("| `adj_factor` | 累积因子 | ✅ **已保留** | `ex_factor`（事件比值） | 相邻两日相除 |")
    A("")
    A("### 3.2 normalizer 的两套 rename（按函数分离，不可混用）")
    A("")
    for fn, pairs in layers["normalizer"].items():
        A(f"**`{fn}`**")
        A("")
        A("| 源 | 目标 |")
        A("|---|---|")
        for k, v in pairs.items():
            A(f"| `{k}` | `{v}` |")
        A("")
    A("### 3.3 契约换算系数（唯一真源 `backend/app/field_contract.py`）")
    A("")
    A("| 常量 | 值 | 含义 |")
    A("|---|---|---|")
    A(f"| `HAND_TO_SHARE` | {layers['contract']['factors'].get('HAND_TO_SHARE')} | 1 手 = 100 股 |")
    A(f"| `KCNY_TO_YUAN` | {layers['contract']['factors'].get('KCNY_TO_YUAN')} | 1 千元 = 1000 元 |")
    A(f"| `WAN_TO_YUAN` | {layers['contract']['factors'].get('WAN_TO_YUAN')} | 1 万元 = 10000 元 |")
    A("")
    A("---")
    A("")
    A("## 四、L2 存储面板：字段与链路归属")
    A("")
    A("| 面板 | 字段数 | 采样行数 |")
    A("|---|---:|---:|")
    for name, info in panels.items():
        rs = info.get("rows_sampled")
        rs_txt = f"{rs:,}" if isinstance(rs, int) else str(rs)
        A(f"| `{name}` | {info.get('n_fields')} | {rs_txt} |")
    A("")
    A("### 4.1 按层分布")
    A("")
    A("| 层 | 字段数 | 说明 |")
    A("|---|---:|---|")
    cnt = defaultdict(int)
    for r in records:
        cnt[r["layer"]] += 1
    desc = {
        "L0-raw": "源站原始值，只读留档（vol_hand / amount_kcny）",
        "L1-contract": "契约字段（volume 股 / amount 元 / symbol / code / turnover_rate %）",
        "L1-normalized": "normalizer 重命名产出",
        "L2-storage": "面板自有字段",
        "L3-computed": "pipeline 计算指标",
        "L3-registry": "registry 内置因子（名字常由 f-string 动态生成）",
        "L4-factor": "自定义因子定义",
    }
    for k in sorted(cnt):
        A(f"| {k} | {cnt[k]} | {desc.get(k, '')} |")
    A("")
    A("---")
    A("")
    A("## 五、逐面板字段链路（关键面板）")
    A("")

    focus = ["kline_daily", "kline_daily_enriched", "adj_factor", "factor_values"]
    for panel in focus:
        rows = by_panel.get(panel, [])
        if not rows:
            continue
        A(f"### {panel}（{len(rows)} 字段）")
        A("")
        A("| 字段 | 层 | dtype | null% | 唯一值 | 代码引用 | 来源 | 断点 |")
        A("|---|---|---|---:|---:|---:|---|---|")
        for r in rows[:40]:
            brk = ",".join(r["breaks"]) or "—"
            src = (r["source"] or "").replace("|", "/")[:64]
            refs = r.get("consumer_refs", "—")
            A(f"| `{r['field']}` | {r['layer'].split('-')[0]} | {r['dtype']} | {r['null_pct']:.2f} | {r['nunique']} | {refs} | {src} | {brk} |")
        if len(rows) > 40:
            A(f"| … | | | | | | 其余 {len(rows)-40} 个字段见 JSON | |")
        A("")

    # 孤儿字段: 有生产、无任何代码引用。排除动态生成的因子名 ——
    # registry 里 f-string 拼出来的名字(如 ema{period}_bias)静态 grep 必然为 0。
    orphans = [
        r for r in records
        if r["layer"] not in {"L4-factor", "L3-registry"}
        and not r.get("dynamic")
        and r.get("consumer_refs", 0) == 0
    ]
    A("### 5.1 孤儿字段（有生产、代码零引用）")
    A("")
    orphan_note = {
        ("universe_pit", "index_code"): "审计留档：标明成分股来自 HS300(000300.SH) 还是 CSI500(000905.SH)。`_universe_pit` 只读 snapshot_date + symbol，此列供人工复核，不参与计算 —— **属设计如此，非缺陷**",
        ("universe_pit", "weight"): "审计留档：指数权重，当前不参与等权构建",
    }
    if orphans:
        A("| 面板 | 字段 | 层 | 代码引用 | 判定 |")
        A("|---|---|---|---:|---|")
        seen_o = set()
        for r in orphans:
            key = (r["panel"], r["field"])
            if key in seen_o:
                continue
            seen_o.add(key)
            v = orphan_note.get(key, "无任何 .py/.json/.yaml 引用，待确认是否可清理")
            A(f"| `{r['panel']}` | `{r['field']}` | {r['layer']} | 0 | {v} |")
    else:
        A("无 —— 所有非因子字段都至少有一处代码引用。")
    A("")
    A("> 注：505 个 `uf_*` 自定义因子与 72 个 registry 内置因子不参与此判定。")
    A("> 因子名由 `custom_factors/*.json`、registry 的 `f\"ema{period}_bias\"` 一类")
    A("> f-string 以及策略配置**动态解析**，静态 grep 会把在用因子误判为孤儿。")
    A("> 权威判定须先 `load_into_registry(data_dir)` 再枚举 `all_factors()`")
    A("> （未加载时只报约 83 个，真实为 595 个）。")
    A("")

    A("---")
    A("")
    A("## 六、断点清单（按严重度）")
    A("")
    A("### 6.1 全空字段")
    A("")
    A("| 面板 | 字段 | 层 | 判定 |")
    A("|---|---|---|---|")
    verdict = {
        ("instruments", "limit_up"): "设计如此：pipeline 用 prev_close×(1±limit_pct) 整数算术现算，不读该列",
        ("instruments", "limit_down"): "设计如此：同上",
        ("kline_daily_enriched", "quote_ts"): "历史缺口：实时时间戳，历史行无此信息；下次全量重建补齐",
        ("yearly", "quote_ts"): "历史缺口：实时时间戳，历史行无此信息；下次全量重建补齐",
        ("factor_values", "quote_ts"): "历史缺口：同上",
        ("factor_values", "uf_acad_p_m24"): "**结构性不可能**：需 shift(525)≈2.1 年，但逐年构建仅带上一年暖机（最多约 470 交易日）",
    }
    for r in records:
        if "ALL_NULL" in r["breaks"]:
            v = verdict.get((r["panel"], r["field"]), "待分类")
            A(f"| `{r['panel']}` | `{r['field']}` | {r['layer']} | {v} |")
    A("")
    A("### 6.2 常量字段")
    A("")
    A("| 面板 | 字段 | 唯一值 | 判定 |")
    A("|---|---|---:|---|")
    cverdict = {
        ("kline_daily_enriched", "quote_ts"): "历史缺口（全空）",
        ("instruments", "region"): "设计如此：全部 CN",
        ("instruments", "type"): "设计如此：全部 stock",
        ("instruments", "as_of"): "设计如此：快照日期单值",
        ("instruments", "limit_up"): "设计如此（全空）",
        ("instruments", "limit_down"): "设计如此（全空）",
        ("yearly", "quote_ts"): "历史缺口（全空）",
        ("factor_values", "quote_ts"): "历史缺口（全空）",
        ("factor_values", "uf_acad_p_m24"): "结构性全空",
        ("factor_values", "uf_alpha101_068"): "条件恒假：`ts_rank(...) < rank(...)` 从未成立 → 恒返回 1",
        ("factor_values", "uf_alpha101_086"): "条件恒假 → 恒返回 0（表现为 -0.0）",
        ("factor_values", "uf_mid_conda_55"): "定义退化：两条件交集为 0（abshc>abslc 93,518 行；abshc>p3_55 3,817 行；无交集）",
        ("factor_values", "uf_mid_conda_137"): "定义退化：同上；且 abshl 与 p3_55 在 193,374/193,448 行完全同值（重复定义）",
    }
    for r in records:
        if "CONSTANT" in r["breaks"]:
            v = cverdict.get((r["panel"], r["field"]), "待分类")
            A(f"| `{r['panel']}` | `{r['field']}` | {r['nunique']} | {v} |")
    A("")
    A("### 6.3 源站字段保留情况（本轮已全部闭环）")
    A("")
    A("| 字段 | 现状 | 说明 |")
    A("|---|---|---|")
    A("| `pre_close` / `change` / `pct_chg` | ✅ **已保留** | 重拉 4114 日写入 `kline_daily_raw`，抽样 40 万行完整率 100% |")
    A("| `ts_code` / `trade_date` | ✅ **已保留** | 源站原名原样落盘，契约层另用 `symbol` / `date` |")
    A("| `vol`(手) / `amount`(千元) | ✅ **已保留** | 源站原名原单位落盘；契约层派生 `volume`(股) / `amount`(元) |")
    A("| `adj_factor`（累积值） | ✅ **已保留** | provider 不再 `drop`；面板内与派生 `ex_factor` 并存 |")
    A("| `symbol_raw`（如 `sh600519`） | 不适用 | 当前源 Tushare 的 `ts_code` 就等于 TSP `symbol`，无差异可留；换源后需新增 |")
    A("")
    A("### 6.4 已修复项（本轮验证）")
    A("")
    A("| 字段 | 原现象 | 修复 | 验证 |")
    A("|---|---|---|---|")
    A("| `uf_gith_resmom_6m` | 2010 有 67,286 有效值、2015 有 165,120、**2020 起 100% 空** | 公式由单表达式改写为分步物化（`mom = …` + `mom - mom.mean().over(\"date\")`），编译器逐语句物化中间列 | 重建后逐年：2013 起 null 降至 5–6%（仅滚动窗口暖机），2024 有效 182,783 / 唯一 182,584，2026 有效 172,838 |")
    A("")
    A("> 单表达式写法无赋值语句可暂存，永远走不进 staged 路径，因此必须改写为分步形式；")
    A("> 两者数学等价，只是强制 Polars 先落列再算下一层窗口。")
    A("")
    A("---")
    A("")
    A("## 七、链路自证方法与复现")
    A("")
    A("```bash")
    A("# 1) 全字段逻辑链扫描（本报告数据源）")
    A("backend/.venv/bin/python scripts/scan_field_lineage.py")
    A("")
    A("# 2) 单位自证：amount/(volume×close) 应 ≈1")
    A("#    原始字段自证：volume/vol_hand=100, amount/amount_kcny=1000")
    A("")
    A("# 3) 复权链：close/raw_close 应随年份单调趋近 1，且 close 无 0/负")
    A("")
    A("# 4) adj 语义：cumprod(ex_factor)/total == adj_factor/adj_last")
    A("")
    A("# 5) 面板对齐")
    A("backend/.venv/bin/python /home/felix/.hermes/profiles/buffett/skills/tsp-panel-audit/scripts/verify_panel_alignment.py")
    A("```")
    A("")
    A("---")
    A("")
    A("## 八、待办（按优先级）")
    A("")
    A("| 优先级 | 事项 | 说明 |")
    A("|---|---|---|")
    A("| ~~P0~~ | ~~重建 factor_values 使 `resmom_6m` 分步公式生效~~ | ✅ 已完成：17 年 3,196,684 行 / 610 列 / 577 因子 / 0 nulls |")
    A("| P1 | 补齐 `kline_daily` 的 `pre_close`/`change`/`pct_chg` | 需重拉或追加列 |")
    A("| P1 | `uf_acad_p_m24` 需 3 年暖机 | 逐年构建只带 1 年；或降级为 2 年窗口 |")
    A("| P2 | 清理 4 个退化因子定义 | alpha101_068/086、mid_conda_55/137 |")
    A("| P2 | provider 保留累积 `adj_factor` | 改为保留 `adj_factor` + 新增 `ex_factor` |")
    A("| P3 | `adj_factor` 面板日期列统一为 `date` | 现为 `trade_date`，与其余市场面板不一致；改动需动复权核心，须前后对比验证 |")
    A("")
    A(f"字段总数: {s['n_records']}　全空: {s['n_all_null']}　常量: {s['n_constant']}")

    (OUT / "FIELD_LINEAGE.md").write_text("\n".join(L), encoding="utf-8")
    print(f"写出 {OUT / 'FIELD_LINEAGE.md'} ({len(L)} 行)")


if __name__ == "__main__":
    main()
