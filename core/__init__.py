# -*- coding: utf-8 -*-
"""
川叶打包助手的核心模块
====================================================================

  ai_client     —— OpenAI 兼容的 AI 客户端（BYOK，用户自带 Key）
  migrate_check —— 可迁移性体检（哪些库迁不到 Android）
  registry      —— 多语言打包器注册表

这些模块都是**纯 Python 标准库**，没有任何第三方依赖。
"""

from . import ai_client, migrate_check, registry

__all__ = ["ai_client", "migrate_check", "registry"]
