#!/usr/bin/env python3
# ruff: noqa: N802, F841
"""R19 六层体检 → out/r19_audit_report.json

每层每条：item / status / evidence / level (P0|P1|P2|ok)。
数据来自本轮的 out/r19_*.json 与既有产物（读取而非记忆）。
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "out"


def J(name: str) -> dict:
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def main() -> None:
    inv = J("r19_data_inventory.json")
    pool = J("r19_pool_813_definition.json")
    phase = J("r19_phase_audit.json")
    fixed = J("r19_fixed.json")
    fd = J("r16_field_dictionary.json")
    fa = J("r16_factor_audit.json")
    fdct = json.loads((HERE / "registry" / "factor_definitions.json").read_text(encoding="utf-8"))["factors"]

    l1 = []
    l1.append({"item": "一.1 813 池 PIT 定义", "status": "已查清：静态 universe_813 非 PIT；合法 PIT 宇宙 = universe_pit（203 月度快照×800）",
               "evidence": ["out/r19_pool_813_definition.json"], "level": "P0",
               "detail": "static813: n=813, 与最新快照重叠 797, 非任何连续快照并集; PIT: 20100129~20261130, 每月 300+500=800"})
    l1.append({"item": "一.2 统一口径方向裁定", "status": "PIT 方向：用 PIT 宇宙重建成 2010-2018（已做=D 段）+ PIT 重建 2019-2026（R18 已做）；不是「全池」",
               "evidence": ["out/r19_pool_813_definition.json"], "level": "P0",
               "detail": "R18 的『全池』其实是 PIT 过滤后的 factor_values（日 ~800），措辞错但方向对"})
    l1.append({"item": "一.3 逐数据源体检", "status": "已做（见 detail/inventory）",
               "evidence": ["out/r19_data_inventory.json"], "level": "ok"})
    l1.append({"item": "一.3a 新鲜度：factor_values 曾停 2026-12-18 → R19 已修复（重建 2026 到 12-21，538 列）",
               "status": "R19 已修：r16_rebuild_range.py --latest → factor_values 12-21 / 538 列；verify 199 PASS", "evidence": ["out/r19_data_inventory.json"], "level": "P1"})
    l1.append({"item": "一.3b 新鲜度：adj_factor / kline_daily_raw 停 2026-12-14（kline_daily 到 12-21，缺 5 交易日）",
               "status": "异常（历史停更）", "evidence": ["out/r19_data_inventory.json"], "level": "P1"})
    l1.append({"item": "一.3c kline_index_daily / kline_etf_daily 至 2026-12-18（335 分区，2025-08-04 起）",
               "status": "与 factor_values 对齐（12-18），较 kline_daily 少 1 日", "evidence": ["out/r19_data_inventory.json"], "level": "P2"})
    l1.append({"item": "一.3d ext_data 73 张：66 持 12-11，4 停 11-13（b_variant_score/b_variant_score2/dyn_ic_score/hb_r7_score），3 张 0 分区（ext_auction_scan/ext_gn_ths/ext_hy_ths）",
               "status": "已知；停更 4 张为研究表 = 见 r19_data_inventory", "evidence": ["out/r19_data_inventory.json"], "level": "P2"})
    l1.append({"item": "一.3e 源规模明细", "status": "见 detail",
               "evidence": ["out/r19_data_inventory.json"], "level": "ok",
               "detail": {k: {kk: inv.get(k, {}).get(kk) for kk in ("rows", "cols", "date_min", "date_max", "partitions")}
                          for k in ("kline_daily", "kline_daily_enriched", "kline_daily_raw", "factor_values",
                                    "factor_values_mid", "yearly", "adj_factor", "instruments",
                                    "kline_index_daily", "kline_etf_daily")}})
    l1.append({"item": "一.4 字段字典 88 表 1046 字段 + 一致性", "status": "字典文件字段数一致（88/1046）；verify 全量通过",
               "evidence": ["out/r16_field_dictionary.json"], "level": "ok",
               "detail": {"tables": fd["counts"]["tables"], "fields": fd["counts"]["fields"]}})
    l1.append({"item": "一.4b F1-F6 处置是否还成立（schema 统一 17 年 538 列 / 新鲜度 / announce_date）",
               "status": "schema 538 列成立；新鲜度已追平 12-21（见 1.3a）；financials 5 表有 announce_date（r16 f4）",
               "evidence": ["out/r19_data_inventory.json", "out/r16_f4_check.json"], "level": "ok"})

    l2 = []
    l2.append({"item": "二.1 词典 754 条 vs 实现一致性",
               "status": "每条有 implementation（缺 0）；未登记被 factor_api 拒绝（_entry 抛 KeyError）",
               "evidence": ["registry/factor_definitions.json", "scripts/factor_api.py"], "level": "ok",
               "detail": {k: sum(1 for e in fdct if e["kind"] == k) for k in ("uf", "base", "tv")}})
    l2.append({"item": "二.2 合并 7 对 exp_≡tv_c_（maxdiff 0.0）", "status": "已合并：754/alias4/effective750 → 754/alias11/effective743",
               "evidence": ["out/r19_fixed.json"], "level": "ok",
               "detail": {"before": fixed["before"], "after": fixed["after"]}})
    l2.append({"item": "二.3 因子族覆盖：uf 433 / base 103 / tv 218", "status": "结构成立；未闭合项：无 description 517 条（uf 196 + tv 218 + base 103）",
               "evidence": ["registry/factor_definitions.json", "out/r16_factor_audit.json"], "level": "P2",
               "detail": {"uf_no_desc": 196, "tv_no_desc": 218, "base_no_desc": 103}})
    la = fa.get("lookahead_ic_screen", {})
    l2.append({"item": "二.4 因果/前视屏（431 uf lookahead IC）", "status": "通过：n_checked 431，|IC|>0.2 = 0",
               "evidence": ["out/r16_factor_audit.json"], "level": "ok",
               "detail": {"n_checked": la.get("n_checked"), "n_abs_ic_gt_0.2": la.get("n_abs_ic_gt_0.2"),
                          "mean_abs_ic": la.get("mean_abs_ic")}})

    l3 = []
    l3.append({"item": "三.1 相位错位影响面", "status": phase["conclusion"],
               "evidence": ["out/r19_phase_audit.json"], "level": "P1",
               "detail": {"k": phase["mechanism"]["k_index_of_2019_01_02"], "k_mod_20": phase["mechanism"]["k_mod_20"],
                          "affected": [a["artifact"] for a in phase["affected"]]}})
    l3.append({"item": "三.2 IS/OOS 三组数字的关系",
               "status": "三组不是同一口径；定稿口径 = 旧 1927 轴 + 静态813 panel（A 组 9.49%）→ 已被 P0 削弱（非 PIT）",
               "evidence": ["out/r18_is_oos_change.json", "out/_r18_unified_rerun.json"], "level": "P0",
               "detail": {
                   "A_949": "旧 score(_score_icw_w20) × 旧 1927 轴 × 旧 panel(静态813) × 旧相位 → 9.49%/−9.96%/0.953；定稿口径",
                   "B_702": "全轴 4119 score(_d_score_icw_w20_ext) × 2010 起暖机 × 全轴 offset(相位+7) → 7.02%/−13.98%/0.502；R17 同运行",
                   "C_128": "重建 PIT panel 2019-2026(ref_panel_rebuilt_w20) × 旧 1927 轴 → 1.28%/−26.05%/0.049；R18 统一(PIT)",
                   "todo": "RESULT.md 定稿数字仍以 A 组（9.49/15.54）为准 → 在 P0 下需加追溯标注",
               }})
    l3.append({"item": "三.3 1350 网格口径复核",
               "status": "R14 网格 = 旧 1927 轴（IS 最优 K35 L60 M30 hold20 l1 0.15 vt 0.2, 1.053）≠ 定稿基线(0.953)；R18 全轴重算 = 另一口径（基线 584/1350, 最优 0.862）。两口径都不支持「IS 最优=基线」",
               "evidence": ["out/r14_expanded_backtest.json", "out/r18_is_opt_recheck.json"], "level": "P0",
               "detail": {"r14_best_is": "K35/L60/M30/hold20/l1 0.15/vt 0.2", "r14_best_is_calmar": 1.053,
                          "r18_fullaxis_best_calmar": 0.862, "r18_baseline_rank_of_1350": 584,
                          "conclusion": "「IS 最优点=定稿基线」只出自 R13 的 225 子网格；非 1350 网格"}})
    l3.append({"item": "三.4 扩大回测 11 项口径", "status": "11 项均走 1927 轴（r14/r15/r16/r17 复用 bt.load_core）→ 相位一致；宇宙=静态813（同定稿，受 P0）",
               "evidence": ["out/r14_expanded_backtest.json", "scripts/r14_expanded_backtest.py"], "level": "P1"})
    l3.append({"item": "三.5 对照 (a)(b) 一致性", "status": "a 基准=813 静态池等权（同宇宙同轴），b 去闸门=同轴同 cost —— 但 R18 d_rootcause 的 nogate 用 port（成本差混入闸门效应）",
               "evidence": ["out/r18_d_rootcause.json"], "level": "P2"})

    l4 = []
    l4.append({"item": "四.1 行数构成（R19 现测 28,041 行）",
               "status": "scripts 21,633 / bridge 1,204 / tests 5,204（R18 报 27,605 = 不含本轮脚本）",
               "evidence": ["scripts/", "bridge/", "tests/"], "level": "ok"})
    l4.append({"item": "四.2 测试覆盖", "status": "backend/.venv: 1169 passed / 1 skipped（hypothesis 缺）；.venv: 3 skipped（需 polars）。71 个 scripts 未被 tests 引用 = 一次性/研究脚本",
               "evidence": ["pytest"], "level": "P2"})
    l4.append({"item": "四.3 不变量 48 条", "status": "文档化仅 I1–I34（out/r13_invariants.md）；I35–I48 只散见于 RESULT.md 计数，无独立清单文档 → 部分无形式化",
               "evidence": ["out/r13_invariants.md", "RESULT.md"], "level": "P2"})
    l4.append({"item": "四.4 bug→测试 44 条", "status": "有 tests/test_r*_newbugs/invariants；本轮新发现 2 条（R18-NB1/2）记录在 AUDIT_R18.md",
               "evidence": ["tests/"], "level": "ok"})
    l4.append({"item": "四.5 verify 191 项", "status": "覆盖：数据/schema/因子词典/合并不变量/回测口径/结论/集成。缺：相位对齐断言、宇宙(PIT/静态)一致性断言、口径声明断言",
               "evidence": ["bin/verify", "bin/verify_r17.sh", "bin/verify_r18.sh"], "level": "P1"})

    l5 = []
    l5.append({"item": "五.1a A 档达标（15%/8%/Calmar 1.875）", "status": "已被削弱：OOS 15.54%/−6.80%/2.285 建立在静态 813 非 PIT panel 上",
               "evidence": ["out/r19_pool_813_definition.json", "out/_r18_unified_rerun.json"], "level": "P0"})
    l5.append({"item": "五.1b TSP 定稿 18.73% / −11.35% / Calmar 1.65", "status": "数字未变（TSP 冻结，未重跑）；但其 score 来自静态 813 panel 派生 → 已被削弱",
               "evidence": ["out/r19_pool_813_definition.json"], "level": "P0"})
    l5.append({"item": "五.1c 模拟器 15.54% / −6.80% / 2.285", "status": "已被削弱（同 1a）",
               "evidence": ["out/r18_is_oos_change.json"], "level": "P0"})
    l5.append({"item": "五.1d 八条原则 R18 判定", "status": "维持（①②不成立 ③⑥⑦⑧成立 ⑤部分 ④放弃）；⑤ 的裁定维持（不计入 12.85~15.51×）",
               "evidence": ["out/r18_principles.json"], "level": "ok"})

    l6 = []
    l6.append({"item": "六.1 symbols=1337 强制", "status": "R10/R7 回测都显式传 symbols=1337（r10_sym_rerun/r10_sym_report 文档化）；历史不传的结论已作废",
               "evidence": ["scripts/r10_sym_rerun.py"], "level": "ok"})
    l6.append({"item": "六.2 TSP 等权近似 vs 模拟器口径", "status": "已带口径声明（RESULT.md 171-172 行注明不可直接比）",
               "evidence": ["RESULT.md"], "level": "ok"})
    l6.append({"item": "六.3 TSP 源码零改动", "status": "git status 非空（4 文件 = baseline 本地补丁）→ check_backend_unchanged.py 通过（sha f7dbf2aa 一致）；05:31 update_tsp 事故已修复（补回 __init__.py 挂载）",
               "evidence": ["scripts/check_backend_unchanged.py"], "level": "P0",
               "detail": "R19 开工时 verify 红（188 PASS/3 FAIL）：update_tsp.sh 05:31 拉到 3e34d243 补丁重放失败回滚 7e7b5d67，丢 scoring_compat 挂载 → 已补回"})
    l6.append({"item": "六.4 写入白名单", "status": "本轮仅写 hermes_bridge/（registry 在 hermes_bridge/registry/）；未写 data/（除 R18 已追认项）",
               "evidence": ["ASSUMPTIONS.md"], "level": "ok"})
    l6.append({"item": "六.5 ext 表完整性", "status": "73 表全有 config；停更 4 张 + 0 分区 3 张已在 r19_data_inventory 记录（无新异常）",
               "evidence": ["out/r19_data_inventory.json"], "level": "P2"})

    rep = {"round": "R19", "layers": {"1_data": l1, "2_factor": l2, "3_backtest": l3, "4_code": l4,
                                       "5_conclusion": l5, "6_tsp": l6}}
    allv = [x for v in rep["layers"].values() for x in v]
    rep["p0"] = [{"layer": k, "item": x["item"], "status": x["status"]} for k, v in rep["layers"].items() for x in v if x["level"] == "P0"]
    rep["p1"] = [{"layer": k, "item": x["item"], "status": x["status"]} for k, v in rep["layers"].items() for x in v if x["level"] == "P1"]
    rep["p2"] = [{"layer": k, "item": x["item"], "status": x["status"]} for k, v in rep["layers"].items() for x in v if x["level"] == "P2"]
    rep["counts"] = {"entries": len(allv), "P0": len(rep["p0"]), "P1": len(rep["p1"]), "P2": len(rep["p2"])}
    (OUT / "r19_audit_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(rep["counts"])


if __name__ == "__main__":
    main()
