import logging

import anthropic

try:
    import httpx2 as httpx
except ImportError:
    import httpx

log = logging.getLogger(__name__)

KEY_MESSAGE = "API key rejected. Check you API KEY in .env!"
NO_CONNECTION = "Can't reach the API. Check your internet connection!"

class AnswerError(Exception):
    """A short message that is safe to show."""

def make_client(cfg, api_key):
    if not api_key:
        return None
    return anthropic.Anthropic(
        api_key=api_key, max_retries=cfg.max_retries,

        # The first value applies to each wait for data, so to each streamed piece.
        timeout=anthropic.Timeout(cfg.api_timeout, connect=cfg.connect_timeout))

class LLM:
    def __init__(self, client, cfg):
        self.client = client
        self.cfg = cfg

    def stream(self, system, user):
        """Yield the answer piece by piece; raise AnswerError on any failure."""
        if self.client is None:
            log.error("no API key set")
            raise AnswerError(KEY_MESSAGE)
        timeout = f"No response for {self.cfg.api_timeout:g}s. Try again."
        received = False
        try:
            with self.client.messages.stream(
                    model=self.cfg.model, max_tokens=self.cfg.max_tokens, system=system,
                    messages=[{"role": "user", "content": user}]) as stream:
                for text in stream.text_stream:
                    received = received or bool(text.strip())
                    yield text
                final = stream.get_final_message()
            if not received:
                raise AnswerError("The model returned an empty response. Try again.")
            if final.stop_reason == "max_tokens":
                yield " …(cut off at the length limit)"
        except anthropic.AuthenticationError as e:
            self._fail(KEY_MESSAGE, e)
        except anthropic.APITimeoutError as e:   # before APIConnectionError: it is a subclass
            connect = isinstance(e.__cause__, httpx.ConnectTimeout)
            self._fail(NO_CONNECTION if connect else timeout, e)
        except anthropic.APIConnectionError as e:
            self._fail(NO_CONNECTION, e)
        except anthropic.APIStatusError as e:
            self._fail(f"API error ({e.status_code}). Try again.", e)
        except httpx.TimeoutException as e:      # mid-stream errors arrive unwrapped
            self._fail(timeout, e)
        except httpx.HTTPError as e:
            self._fail(NO_CONNECTION, e)
        except anthropic.AnthropicError as e:
            self._fail("API error. Try again.", e)

    @staticmethod
    def _fail(message, error):
        log.error("API call failed: %s", message, exc_info=error)
        raise AnswerError(message) from None
