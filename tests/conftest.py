"""Direct-mode test shim for the EqComparative prompt template.

genlayer-test 0.30.2 direct mode routes plain ExecPrompt requests to
LLM mocks but does not route ExecPromptTemplate requests (used by
gl.eq_principle.prompt_comparative's validator) anywhere, so
run_validator() cannot complete. This shim handles the EqComparative
template the way the real template model would for this contract's
principle: two verdicts are equivalent iff their `supported` booleans
match (reasoning wording is allowed to differ).
"""

import json

from gltest.direct import wasi_mock


def _supported_of(answer) -> bool:
    text = str(answer)
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end <= start:
        return False
    try:
        return bool(json.loads(text[start : end + 1]).get("supported"))
    except Exception:
        return False


_original_handle_gl_call = wasi_mock._handle_gl_call


def _handle_gl_call_with_templates(vm, request):
    if isinstance(request, dict) and "ExecPromptTemplate" in request:
        data = request["ExecPromptTemplate"]
        if data.get("template") == "EqComparative":
            agree = _supported_of(data.get("leader_answer")) == _supported_of(
                data.get("validator_answer")
            )
            return {"ok": agree}
    return _original_handle_gl_call(vm, request)


wasi_mock._handle_gl_call = _handle_gl_call_with_templates
