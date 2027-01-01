# 升级兼容层: v0.5.3 起 T2 守卫的本地补丁（rolling_corr/rolling_kurtosis/arctan…）随包迁移遗失
from app.factors.t2_compat import install as _install_t2_compat  # noqa: E402

_install_t2_compat()
