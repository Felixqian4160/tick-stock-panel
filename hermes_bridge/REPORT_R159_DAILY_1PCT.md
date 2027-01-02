# REPORT_R159 —— 「每天复利 1% × 250 日 = 12.03x」可行性测（hold=1 日频）

> 预注册 `PREREG_R159_DAILY_1PCT.md`

## 结果（C00 分数，只改 hold）

| hold | IS CAGR | OOS CAGR | OOS MDD | OOS Calmar |
|---:|---:|---:|---:|---:|
| **1（日频）** | −26.38% | **−21.69%** | −37.87% | −0.57 |
| 5 | −3.61% | 1.83% | −7.55% | 0.25 |
| 20（基线） | 2.57% | 7.93% | −6.02% | 1.33 |

## 判定

**未过**：hold=1 日频 OOS −21.69% → **「每天 1%」在日频下不可行**（成本 0.0014 往返 × 每日 ≈ 年化 35% 成本）；
hold 越短越差（1 < 5 < 20）→ 不是「更频繁=更好」。

**结论**：**每天 1% 目标独立证伪**（这条路径），**不因 10× 已证伪而放弃** → 需新路径（日频低换手高胜率信号 / 日内 T0 需分钟数据=边界外）。

**不改变 R86 上限推导。**

## 复现

```bash
cd hermes_bridge
../backend/.venv/bin/python - <<'EOF'
import sys; sys.path.insert(0,'scripts')
import r29_candidates as R
d=R.load(); vol=R.vol_matrix(d['ret'],60)
exp=np.minimum(R.causal_ladder(d['breadth'],0.65,0.20), R.causal_ladder(d['mom60'],0.00,-0.10))
for h in (1,5,20):
    r=R.run_candidate({'name':f'h{h}','desc':'','score':d['score'],'exposure':exp,'hold':h}, d, vol)
    print(h, r['oos']['cagr'], r['oos']['calmar'])
EOF
```
