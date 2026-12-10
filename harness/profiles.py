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
}
