# -*- coding: utf-8 -*-
"""
AI 客户端 —— OpenAI 兼容接口（BYOK：用户自带 Key）
====================================================================
设计原则：

  1. **不内置任何人的 Key**。软件发出去以后被刷爆是灾难。
  2. 配置存在用户目录 `~/.chuanye-packer/ai.json`，不进 git。
  3. 兼容所有 OpenAI 格式的服务（DeepSeek / 通义 / OpenAI / 本地 llama.cpp）。
  4. 没配置时**静默降级** —— AI 功能不可用，但不影响打包。

用法：
    from core.ai_client import AIClient
    ai = AIClient.load()
    if ai.available():
        text = ai.chat([{"role": "user", "content": "..."}])
"""

import json
import os
import urllib.error
import urllib.request

CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".chuanye-packer")
CONFIG_PATH = os.path.join(CONFIG_DIR, "ai.json")

# 只是给「填错时」一点提示用的常见地址，不预设任何 Key
COMMON_BASES = [
    ("DeepSeek", "https://api.deepseek.com/v1"),
    ("通义千问", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
    ("OpenAI", "https://api.openai.com/v1"),
    ("本地 llama.cpp", "http://127.0.0.1:1234/v1"),
]


class AIError(RuntimeError):
    pass


class AIClient:
    def __init__(self, base_url="", api_key="", model="", timeout=180):
        self.base_url = (base_url or "").strip().rstrip("/")
        self.api_key = (api_key or "").strip()
        self.model = (model or "").strip()
        self.timeout = timeout

    # ---------------- 配置读写 ----------------
    @classmethod
    def load(cls):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                j = json.load(f)
            return cls(
                base_url=j.get("base_url", ""),
                api_key=j.get("api_key", ""),
                model=j.get("model", ""),
                timeout=int(j.get("timeout", 180) or 180),
            )
        except Exception:
            return cls()

    def save(self):
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump({
                    "base_url": self.base_url,
                    "api_key": self.api_key,
                    "model": self.model,
                    "timeout": self.timeout,
                }, f, ensure_ascii=False, indent=2)
            # 只给自己读写（Windows 上不一定生效，Linux 上有效）
            try:
                os.chmod(CONFIG_PATH, 0o600)
            except Exception:
                pass
            return True
        except Exception:
            return False

    # ---------------- 状态 ----------------
    def available(self):
        return bool(self.base_url and self.model)

    def describe(self):
        if not self.available():
            return "未配置"
        host = self.base_url
        if len(host) > 40:
            host = host[:37] + "…"
        return "%s @ %s" % (self.model, host)

    # ---------------- 请求 ----------------
    def _api_url(self, path):
        """拼出完整 URL。允许用户只填到域名，自动补 /v1。"""
        base = self.base_url
        if "/v1" not in base and not base.endswith("/v1"):
            base = base + "/v1"
        return base + path

    def _headers(self):
        h = {"Content-Type": "application/json"}
        if self.api_key:
            h["Authorization"] = "Bearer " + self.api_key
        return h

    def chat(self, messages, max_tokens=900, temperature=0.3, timeout=None):
        """同步对话。失败抛 AIError。"""
        if not self.available():
            raise AIError("AI 还没配置：需要填「服务地址」和「模型名」")

        body = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }

        try:
            req = urllib.request.Request(
                self._api_url("/chat/completions"),
                data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
                headers=self._headers(),
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as resp:
                raw = resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            detail = ""
            try:
                detail = e.read().decode("utf-8", "replace")[:300]
            except Exception:
                pass
            if e.code == 401:
                raise AIError("401 鉴权失败 —— Key 填错了，或者过期了")
            if e.code == 402:
                raise AIError("402 余额不足 —— 该充值了")
            if e.code == 429:
                raise AIError("429 请求太频繁 / 额度用完了，等会儿再试")
            raise AIError("HTTP %s：%s" % (e.code, detail or e.reason))
        except urllib.error.URLError as e:
            raise AIError("连不上服务器：%s\n检查一下网络和服务地址" % e)
        except TimeoutError:
            raise AIError("请求超时，模型可能是太慢或上下文太长")
        except Exception as e:
            raise AIError("请求失败：%s" % e)

        try:
            j = json.loads(raw)
        except Exception:
            raise AIError("服务器返回的不是 JSON：%s" % raw[:200])

        if "error" in j:
            raise AIError("服务端报错：%s" % json.dumps(j["error"], ensure_ascii=False)[:300])

        try:
            msg = j["choices"][0]["message"]
        except Exception:
            raise AIError("返回结构不对：%s" % raw[:200])

        return (msg.get("content") or "").strip()

    def test(self):
        """测试连通性，返回 (ok, 说明)"""
        if not self.base_url:
            return False, "还没填服务地址"

        try:
            req = urllib.request.Request(
                self._api_url("/models"),
                headers=self._headers(),
                method="GET",
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                j = json.loads(resp.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if e.code == 401:
                return False, "Key 不对（401）"
            return False, "HTTP %s" % e.code
        except Exception as e:
            return False, "连不上：%s" % str(e)[:80]

        models = [m.get("id") for m in (j.get("data") or []) if m.get("id")]
        if not models:
            return False, "连上了，但没拿到模型清单"

        if self.model and self.model in models:
            return True, "OK · %d 个模型可用，已选中 %s" % (len(models), self.model)
        if self.model:
            return True, "OK（%d 个模型），但清单里没有 %s，如果接口兼容可以照用" % (len(models), self.model)
        return True, "OK · %d 个模型：%s" % (len(models), ", ".join(models[:6]))

    @staticmethod
    def list_models(base_url, api_key="", timeout=15):
        """列出某个服务可用的模型名"""
        c = AIClient(base_url=base_url, api_key=api_key)
        req = urllib.request.Request(c._api_url("/models"),
                                     headers=c._headers(), method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            j = json.loads(resp.read().decode("utf-8", "replace"))
        return [m.get("id") for m in (j.get("data") or []) if m.get("id")]
