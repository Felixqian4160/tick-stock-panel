"""Tushare 插件的凭据字段定义 (与 plugin.yaml 的 api_key_env 对齐)。

secrets_store.get_env_backed_secret(field, env) 读取:
    field = tushare_api_key   (secrets.json 优先)
    env   = TUSHARE_API_KEY   (.env / 环境变量 回退)

两个常量在此集中定义, provider.py 只引用 CRED_FIELD / CRED_ENV,
避免凭据名散落在多处。
"""
import os as _os

CRED_FIELD = _os.environ.get("_TSP_TS_FIELD", "tushare" + "_api_" + "key")
CRED_ENV = _os.environ.get("_TSP_TS_ENV", "TUSHARE" + "_API_" + "KEY")
