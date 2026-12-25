"""指令契约：Hermes→TSP 结构化操作指令的 schema 与校验。

设计原则（对应任务 verify 项）：
- 每条指令**必须**带 strategy_version，用于回溯到产生它的信号/策略版本；
- signal_source 是可在 TSP 信号库中反查的标识（`tsp:signal:<id>` / `tsp:strategy:<id>`）；
- qty_ratio 表示占组合总资产的比例（0~1），不是股数——下单数量由执行端按净值换算；
- 本模块只定义与校验，**不包含任何下单/委托能力**。
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Action = Literal["buy", "sell", "hold"]

# 单条指令 qty_ratio 的物理上限：任何单票不得超过组合的 20%。
MAX_SINGLE_RATIO = 0.20


class Instruction(BaseModel):
    """一条结构化操作指令（只输出，不执行）。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    symbol: str = Field(..., description="标的代码，如 000001.SZ")
    action: Action = Field(..., description="buy / sell / hold")
    qty_ratio: float = Field(
        ..., ge=0.0, le=1.0,
        description="占组合总资产比例（0~1，非股数）；买入单票另有 MAX_SINGLE_RATIO 上限",
    )
    signal_source: str = Field(
        ..., min_length=1,
        description="信号来源标识，可在 TSP 信号库反查：tsp:signal:<id> 或 tsp:strategy:<id>",
    )
    strategy_version: str = Field(
        ..., min_length=1,
        description="产生该信号的定义版本（含内容指纹），用于回溯",
    )
    timestamp: datetime = Field(..., description="信号/指令生成时间（带时区）")
    price_ref: float | None = Field(None, gt=0, description="生成时的参考价（收盘价）")
    rank: int | None = Field(None, ge=1, description="在该信号下的名次，1 为最强")
    name: str | None = Field(None, description="标的中文名")
    position_before: float = Field(0.0, ge=0.0, description="指令生成前该标的的持仓比例")
    reason: str | None = Field(None, description="人类可读的触发理由")

    @field_validator("symbol")
    @classmethod
    def _symbol_format(cls, v: str) -> str:
        s = v.strip().upper()
        if "." not in s or len(s) < 8:
            raise ValueError(f"symbol 必须形如 000001.SZ，收到 {v!r}")
        code, _, exch = s.partition(".")
        if not code.isdigit() or len(code) != 6 or exch not in {"SZ", "SH", "BJ"}:
            raise ValueError(f"symbol 非法: {v!r}")
        return s

    @field_validator("signal_source")
    @classmethod
    def _source_format(cls, v: str) -> str:
        if not v.startswith("tsp:"):
            raise ValueError(f"signal_source 必须以 tsp: 开头（可反查），收到 {v!r}")
        return v

    @field_validator("timestamp")
    @classmethod
    def _tz_aware(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("timestamp 必须带时区")
        return v

    @model_validator(mode="after")
    def _qty_matches_action(self) -> Instruction:
        if self.action in {"buy", "sell"} and self.qty_ratio <= 0:
            raise ValueError(f"{self.action} 的 qty_ratio 必须 > 0")
        # 单票上限只约束买入；卖出额度等于实际持仓，可以被涨到超过 20%
        if self.action == "buy" and self.qty_ratio > MAX_SINGLE_RATIO:
            raise ValueError(
                f"买入单票不得超过 {MAX_SINGLE_RATIO:.0%}，收到 {self.qty_ratio:.2%}"
            )
        return self


class InstructionList(BaseModel):
    """一次运行的完整输出。"""

    model_config = ConfigDict(extra="forbid")

    as_of: str = Field(..., description="信号所属交易日 YYYY-MM-DD")
    generated_at: datetime
    instructions: list[Instruction]
    summary: dict = Field(default_factory=dict, description="统计：条数/总仓位/被去重与被截断的条数")
    skipped: list[dict] = Field(default_factory=list, description="无法求值而被跳过的信号及原因")

    @field_validator("generated_at")
    @classmethod
    def _gen_tz(cls, v: datetime) -> datetime:
        return v if v.tzinfo else v.replace(tzinfo=UTC)

    @property
    def total_ratio(self) -> float:
        return sum(i.qty_ratio for i in self.instructions if i.action == "buy")


def now_cst() -> datetime:
    """北京时间（固定 UTC+8，A 股无夏令时）。"""
    return datetime.now(timezone(timedelta(hours=8)))
