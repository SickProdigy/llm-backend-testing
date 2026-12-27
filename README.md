# LLM backend testing

[Glimmer GGUF compatibility](glimmer-gguf.md) compares the Strata bundle’s GSQ-RCO file with Unsloth UD in CPU-only llama.cpp. The tool comparison is incomplete.

[Billing deadline and guidance repeats](p100.md#billing-deadline-and-guidance-repeats) record memory, speed and token volume across six attempts.

[Milestone 3](p100.md#milestone-3) compares repeated runs of one scanner repair, including both timings and memory peaks.

[Milestone 2](p100.md#milestone-2) compares generation speed, token volume and memory over three attempts per model on the same project.

[Milestone 1 resource measurements](p100.md#milestone-1) cover two full seven-assignment runs, including a four-turn PR.

We measure how quickly a single Tesla P100 16 GB can serve a coding agent. Each comparison changes one serving choice and records what the inference server actually did. The first tests use llama.cpp with Qwen3.6-27B IQ3_S at 65,536 tokens.

## Hermes coding workflow

Qwen4-35B-A3B IQ2_XXS completed a tested fork PR and a requested update in **9m 18s with built-in speculation** and **9m 29s with ordinary decoding**. The 11-second gap is small for a single attempt. Both used a 512-token reasoning budget. Reducing the budget sped up a short Python function and slowed down the full task.

All three Qwen4 quantizations passed the two-turn task with ordinary decoding. IQ2_XXS took 9m 29s, IQ3_XXS took 12m 47s and Q3_K_XL took 16m 03s. Qwen3-Next 80B passed the short Python check. The operator stopped the two 80B PR attempts for disk and memory pressure.

[See the PR comparison, long-context retrieval, 80B trials and reproduction steps](p100.md).

## December 21 results

| Decision | Observed result |
| --- | --- |
| Qwen4-35B-A3B at 64K | Automatic placement was fastest at 1.68 s per warm full request. The mmap expert cache saved 2.60 GiB of VRAM. Direct I/O took 2.44 s. |
| Qwen3.6 conversation reuse | Appending turns reduced median follow-up time from 17.18 s to 4.35 s on a roughly 2,000-token transcript. |
| Llama 3.2 on identical weights | llama.cpp b13449 generated 81.69 tokens/s and Ollama 0.11.4 generated 54.42 tokens/s. |

[Read the experiments, limits, commands and raw measurements](trials.md). Compare times within each experiment. Model size, slot size and prompts differ between experiments.

## Short prompt measurements

Each row summarizes three requests with a 331-token Python prompt and 32 generated tokens. The model was already loaded. Times are medians.

| Scenario | Cached tokens | Prompt processing | Generation | Request time |
| --- | ---: | ---: | ---: | ---: |
| [Full prompt](results/qwen36-iq3-s.json) | 0 | 2,831 ms | 10.43 tok/s | 5.91 s |
| [Identical repeat](results/qwen36-iq3-s.json) | 327 | 241 ms | 10.44 tok/s | 3.29 s |
| [Full prompt, second series](results/qwen36-iq3-s-edited.json) | 0 | 2,828 ms | 10.45 tok/s | 5.87 s |
| [Different final line in cache](results/qwen36-iq3-s-edited.json) | 0 | 2,827 ms | 10.45 tok/s | 5.88 s |

Exact repetition cut request time by 44% through faster prompt processing. Changing the cached final line eliminated the benefit in all three pairs. The next cache test should use a longer shared code prefix and a growing conversation to see how often an agent can reuse work.

## Reproduce the measurements

Use Python 3.9+ and Docker access to an idle single-slot llama.cpp container with curl and cgroup v2 I/O counters. Run from this checkout. The default container is `llama-cpp` on internal port 11430. Override with `--container` and `--port`. Each command requires a new output filename.

```sh
python3 bench.py repeat.json
python3 bench.py --changed edited.json
```

The runner checks for an idle slot before each request. Use a quiet window because the benchmark replaces the slot's previous prompt cache. In each pair, the first request processes the full prompt. The second enables prompt reuse. With `--changed`, an extra untimed request puts a different final line in the cache before the second measurement. Both measured requests still ask for the same completion. Read `cache_n` and `prompt_n` together to verify reuse.

Wall time includes the Docker client and HTTP request. The server reports prompt processing and generation separately. The container I/O delta includes all devices and other activity inside the container. Zero reads can reflect the OS file cache. These measurements exclude startup and agent tools.

The reference server ran build `b13449-0e66caddc`, Q4_0 K/V, six CPU threads, one slot, automatic GPU placement, a 768 MiB fit target and a 16 GiB host memory limit. The synthetic prompt uses raw completion with greedy sampling. Each JSON records the input, settings and individual timings.

## Choose a measurement

- **Time to a verified PR.** Compare [verified PR times](p100.md#time-to-verified-pr) with the same harness and seed. The [harness trials](/SickProdigy/llm-harness-testing) compare agent behavior separately.
- **Memory during inference.** Read [precision and memory](p100.md#precision-and-memory) alongside the [model results](/SickProdigy/agentic-testing-selfhosted). Container memory can include file cache. GPU memory and anonymous host RAM are separate measurements.
- **Context capacity.** The [98K and 128K retrieval trials](p100.md#long-context-retrieval) checked recall near a full slot. The two-turn PR trials used 64K.
- **Memory during training.** See [llm-training-testing](/SickProdigy/llm-training-testing) for adapter updates and checkpoint replay. A GGUF serving footprint alone cannot predict training memory.

## License

This project's original code and documentation are available under the [MIT License](LICENSE). Third-party models, datasets and tools retain their own licenses.
