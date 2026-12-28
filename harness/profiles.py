"""Sampling and reasoning settings per model, for runs that should follow a model card instead of the common default
(temperature 0.2, reply cap 32768). The proxy applies them to every request, so the tool cannot change them.

A run with a profile is recorded under its own folder, so it never mixes with default-setting runs.
"""
PROFILES = {
    # Qwen4-35B-A3B model card (huggingface.co/Qwen/Qwen4-35B-A3B), thinking mode, which is its default. The card suggests
    # a 262144-token reasoning limit; the shared 131072-token context allows less, so the cap is 65536.
    "qwen4-think": {
        "temperature": 1.0, "top_p": 0.95, "top_k": 20, "min_p": 0.0, "presence_penalty": 0.0, "repetition_penalty": 1.0,
        "max_tokens": 65536,
        "chat_template_kwargs": {"preserve_thinking": True, "reasoning_effort": "high"},
    },
    # The same card, non-thinking mode.
    "qwen4-nothink": {
        "temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0.0, "presence_penalty": 1.5, "repetition_penalty": 1.0,
        "max_tokens": 32768,
        "chat_template_kwargs": {"enable_thinking": False, "reasoning_effort": "off"},
    },
    # "qwen4-nothink" with the settings llama.cpp's /v1/messages route drops also sent in extra_params, which it merges in
    # (checked on the build of 2026-12-06 by reading /slots).
    "qwen4-nothink-sent": {
        "temperature": 0.7, "top_p": 0.8, "top_k": 20, "max_tokens": 32768,
        "chat_template_kwargs": {"enable_thinking": False, "reasoning_effort": "off"},
        "extra_params": {"presence_penalty": 1.5, "min_p": 0.0, "repeat_penalty": 1.0},
    },
    # Qwen3.8-Flash-Next, sampling presets from the model card (as mirrored on interfaze.ai; the official card was not
    # reachable). It thinks by default; enable_thinking false turns thinking off (checked on the Framework server, upstream
    # build, 2026-12-11). reasoning_effort "off" is rejected by this model's template, so it is not sent.
    "flash-think": {
        "temperature": 1.0, "top_p": 0.95, "top_k": 20, "min_p": 0.0, "presence_penalty": 0.0, "repetition_penalty": 1.0,
        "max_tokens": 65536,
        "chat_template_kwargs": {},
    },
    "flash-nothink": {
        "temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0.0, "presence_penalty": 1.5, "repetition_penalty": 1.0,
        "max_tokens": 32768,
        "chat_template_kwargs": {"enable_thinking": False},
    },
    # The qwen4-nothink settings for Gufo (2026-12-12). Its /v1/messages route takes no chat_template_kwargs, so thinking off,
    # min_p 0, presence penalty 1.5 and repeat penalty 1 are set when the server is started (--think off ...); only the
    # fields both of its routes accept are sent per request, and the tool's own reasoning settings are dropped.
    "qwen4-nothink-gufo": {
        "temperature": 0.7, "top_p": 0.8, "top_k": 20, "max_tokens": 32768, "strip_reasoning": True,
    },
    "flash-nothink-gufo": {
        "temperature": 0.7, "top_p": 0.8, "top_k": 20, "max_tokens": 32768, "strip_reasoning": True,
    },
    # The publisher's thinking settings (huggingface.co/Qwen/Qwen3.8-Flash-Next, README.md read on 2026-12-29: temperature 1.0, top_p 0.95,
    # top_k 20, min_p 0, presence penalty 0, repetition penalty 1), for the same server as flash-nothink-gufo. A request's own values
    # override the server's `--think off --presence-penalty 1.5`; min_p 0 and repeat penalty 1.0 are the server's already. Effort is not
    # sent, so the model's default (xhigh) applies. The reply limit is that of the other profile: a larger one could overflow the context.
    "flash-think-gufo": {
        "temperature": 1.0, "top_p": 0.95, "top_k": 20, "presence_penalty": 0.0, "max_tokens": 32768, "strip_reasoning": True,
        "thinking": {"type": "enabled"},
    },
}
