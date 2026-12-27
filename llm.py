import json
import logging

import httpx

from config import BASE_URLS, KEY_NAMES, model_name

log = logging.getLogger(__name__)

CUT_OFF = " …(cut off at the length limit)"
EMPTY = "The model returned an empty response. Try again."
BLOCKED = "The answer was blocked by the provider's safety filter. Try rephrasing."

class AnswerError(Exception):
    """A short message that is safe to show."""

class LLM:
    def __init__(self, cfg):
        self.cfg = cfg
        self.model = model_name(cfg)

    def stream(self, system, user):
        raise NotImplementedError

    @property
    def timeout_message(self):
        return f"No response for {self.cfg.api_timeout:g}s. Try again."

    @staticmethod
    def fail(message, error=None):
        log.error("model call failed: %s", message, exc_info=error)
        raise AnswerError(message) from None

    def http_client(self, transport=None):
        return httpx.Client(transport=transport, timeout=httpx.Timeout(
            self.cfg.api_timeout, connect=self.cfg.connect_timeout))

    def http_errors(self, error, unreachable):
        if isinstance(error, httpx.ConnectTimeout):
            self.fail(unreachable, error)
        if isinstance(error, httpx.TimeoutException):
            self.fail(self.timeout_message, error)
        self.fail(unreachable, error)


class OpenAIStyleLLM(LLM):
    def __init__(self, cfg, api_key, transport=None):
        super().__init__(cfg)
        self.api_key = api_key
        self.transport = transport
        self.base_url = (cfg.base_url or BASE_URLS[cfg.provider]).rstrip("/")
        self.name = cfg.provider.capitalize()
        self.key_message = f"{self.name} API key missing or rejected. Check {KEY_NAMES[cfg.provider]} in .env."

    def _status_error(self, response):
        try:
            detail = response.json()["error"]["message"]
        except Exception:
            detail = ""
        code = response.status_code
        if code in (401, 403):
            self.fail(self.key_message)
        if code == 404 or (code == 400 and "model" in detail.lower()):
            self.fail(f"Model '{self.model}' is not available. Set MODEL in .env to a current model name.")
        if code in (413, 429):
            self.fail("Rate limit reached. Wait a minute and try again. Free tiers also have daily limits.")
        log.error("%s error %s: %s", self.name, code, detail[:300])
        self.fail(f"API error ({code}). Try again.")

    def stream(self, system, user):
        if not self.api_key:
            log.error("no %s key set", self.name)
            raise AnswerError(self.key_message)
        body = {"model": self.model, "stream": True, "max_tokens": self.cfg.max_tokens,
                "messages": [{"role": "system", "content": system},
                             {"role": "user", "content": user}]}
        received, finish = False, None
        try:
            with self.http_client(self.transport) as client, client.stream(
                    "POST", f"{self.base_url}/chat/completions", json=body,
                    headers={"Authorization": f"Bearer {self.api_key}"}) as response:
                if response.status_code >= 400:
                    response.read()
                    self._status_error(response)
                for line in response.iter_lines():
                    if not line.startswith("data:") or line[5:].strip() == "[DONE]":
                        continue
                    try:
                        data = json.loads(line[5:])
                    except ValueError:
                        continue
                    if data.get("error"):
                        log.error("%s stream error: %s", self.name, str(data["error"])[:300])
                        self.fail("The provider reported an error. See the log for details.")
                    for choice in data.get("choices") or []:
                        finish = choice.get("finish_reason") or finish
                        text = (choice.get("delta") or {}).get("content")
                        if text:
                            received = received or bool(text.strip())
                            yield text
        except httpx.HTTPError as e:
            self.http_errors(e, "Can't reach the API. Check your internet connection.")
        if not received:
            self.fail(BLOCKED if finish == "content_filter" else EMPTY)
        if finish == "length":
            yield CUT_OFF

def make_llm(cfg, env):
    return OpenAIStyleLLM(cfg, env.get(KEY_NAMES[cfg.provider]))