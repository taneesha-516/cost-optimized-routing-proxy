from types import SimpleNamespace


class FakeClient:
    """Pretends to be OpenAI(). Records what it was asked and returns a canned answer."""

    def __init__(self, text="hi", tokens_in=100, tokens_out=20, status="completed", error=None):
        self.calls = []
        self._error = error
        self._response = SimpleNamespace(
            output_text=text,
            status=status,
            usage=SimpleNamespace(input_tokens=tokens_in, output_tokens=tokens_out),
        )
        self.responses = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        if self._error:
            raise self._error
        return self._response
