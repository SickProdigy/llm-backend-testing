# LLM backend testing

We measure how quickly a single Tesla P100 16 GB can serve a coding agent. Each comparison changes one serving choice and records what the inference server actually did. The first tests use llama.cpp with Qwen3.6-27B IQ3_S at 65,536 tokens.

## First measurements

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

## Next comparisons

1. Compare ordinary llama.cpp placement with expert caching on Qwen4-35B-A3B UD-IQ2_XXS. Record actual CPU/GPU placement, peak host memory including file cache, anonymous memory, swap and sampled VRAM. Aim for 16 GiB host RAM with a 24 GiB trial ceiling.
2. Compare Ollama and llama.cpp with matching weight hashes, context, input tokens and sampling. Verify the model fits each backend and document any differences before ranking them.
3. Measure SSD reads during loading and generation separately. Test sustained reads on a larger model only when the memory measurements justify it.

For each promising setup, hold the Hermes profile fixed and rerun the worker-limit issue and PR follow-up from [llm-harness-testing](/sickprodigy/llm-harness-testing). Check the published code and total time to review. The broader model comparisons live in [agentic-testing-selfhosted](/sickprodigy/agentic-testing-selfhosted).
