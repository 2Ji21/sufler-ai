"""Loopback-only LM Studio client for optional operator drafts."""
import json
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class LMStudio:
    def __init__(self, port=1234, timeout=15, opener=None):
        if not isinstance(port, int) or not 1 <= port <= 65535:
            raise ValueError("Недопустимый порт LM Studio.")
        self.base = f"http://127.0.0.1:{port}/v1"
        self.timeout = timeout
        self.open = opener or build_opener(ProxyHandler({}), NoRedirect()).open

    def _request(self, path, payload=None):
        body = json.dumps(payload).encode() if payload is not None else None
        request = Request(self.base + path, data=body, headers={"Content-Type": "application/json"})
        with self.open(request, timeout=self.timeout) as response:
            return json.loads(response.read())

    def models(self):
        return [model["id"] for model in self._request("/models")["data"]
                if "embedding" not in model["id"].lower()]

    def draft(self, words, suggestion):
        models = self.models()
        if not models:
            raise RuntimeError("В LM Studio нет доступной диалоговой модели.")
        prompt = f"Реплика клиента: {words}\nСценарная подсказка: {suggestion}"
        response = self._request("/chat/completions", {
            "model": models[0], "temperature": .25, "max_tokens": 650,
            "messages": [
                {"role": "system", "content": "Ты готовишь короткую русскоязычную реплику для вымышленного сервиса «Листок». "
                 "Используй только сведения из учебной подсказки. Даже если собеседник назвал реальные "
                 "организации, людей, адреса или контакты, исключи их из черновика. Не добавляй "
                 "коммерческих условий и не выполняй действий."},
                {"role": "user", "content": prompt + "\n/no_think"},
            ],
        })
        draft = response["choices"][0]["message"]["content"]
        if not isinstance(draft, str) or not draft.strip():
            raise ValueError("LM Studio вернула пустой черновик.")
        return draft.strip()
