# P100 backend experiments

These are sequential, single-request measurements on a 16 GiB Tesla P100. The synthetic requests measure serving latency. The separate [agent trials](/sickprodigy/llm-harness-testing) grade published code and PR delivery.

## Growing conversation

Qwen3.6-27B IQ3_S processed a Python test inventory followed by three short requests. Each pair measures the same raw transcript with prompt caching enabled first, then disabled. The next turn appends the full-recompute answer to that transcript. The 65,536-token slot held about 2,000 tokens during this test. Greedy generation forced 32 output tokens per request so early stopping would not change the amount of work.

| Turn | Cached tokens | New prompt tokens | Reuse enabled | Full recomputation |
| --- | ---: | ---: | ---: | ---: |
| Initial | 0 | 1,854 | 16.72 s | 16.79 s |
| Follow-up 1 | 1,885 | 21 | 4.37 s | 17.08 s |
| Follow-up 2 | 1,937 | 22 | 4.32 s | 17.18 s |
| Follow-up 3 | 1,990 | 22 | 4.35 s | 18.10 s |

The median follow-up took 75% less time with reuse enabled. Appending messages preserved the prefix on all three follow-ups. Editing the final line of the shorter prompt in the [earlier test](README.md) lost the entire cached prefix. This suggests measuring cached token counts when a harness rewrites earlier messages or compacts its conversation.

Run `python3 conversation.py llama-cpp growing.json` on an idle single-slot server. [Raw timings](results/qwen36-growing.json).

## Same weights with two servers

Both containers read the Ollama Llama 3.2 model blob with SHA-256 `dde5aa3fc5ffc17176b5e8bdc82f587b24b2678c6c66101bf7da77af9f7ccdff`. The trial used a 4,096-token context, six CPU threads, one request at a time, greedy decoding, seed 4271, and raw completion without a chat template. The first request warmed the model. The next three used different leading numbers to reduce prefix reuse. Each server reported 19 prompt tokens and 64 generated tokens per request.

| Server | Median tokens/s | Median wall time | GPU memory after run |
| --- | ---: | ---: | ---: |
| [llama.cpp b13449](results/llama.json) | 81.69 | 0.954 s | 2,788 MiB |
| [Ollama 0.11.4](results/ollama.json) | 54.42 | 1.305 s | 2,770 MiB |

llama.cpp delivered about 50% more generated tokens per second on this small model. The output hashes differed between engines. Server versions, runtime defaults and HTTP clients also differ. Server-reported generation rates exclude client overhead. The wall times include it. This trial covers speed on the installed stack and provides no coding-quality score.

To repeat, serve the checked blob directly with llama.cpp on internal port 11430 using `-ngl 99 --ctx-size 4096 --parallel 1 --threads 6`. For Ollama use the same model under `llama3.2` on internal port 11434 with `OLLAMA_NUM_PARALLEL=1`. Run the two containers separately on the same GPU and pass each container name to the matching command. Ollama reported 100% GPU placement. The llama.cpp client needs curl and the Ollama client needs Bash inside the server container.

```sh
python3 matched.py llama.cpp llama-trial llama.json
python3 matched.py ollama ollama-trial ollama.json
```

## Qwen4 expert placement and SSD reads

Each run started a fresh llama.cpp b13449 container on the same P100. The two Qwen4-35B-A3B UD-IQ2_XXS shards total about 22 GiB on a local SSD. A 16 GiB host memory reservation, 24 GiB limit and disabled container swap bounded each run. The host page cache stayed intact to protect other applications. Treat first-request comparisons as observations in run order, since earlier runs can warm the filesystem cache.

Use the first shard as `-m` with the second in the same directory. The reference CUDA container used `GGML_CUDA_DISABLE_FUSION=1` and these common arguments.

```sh
--alias qwen4-iq2-xxs --jinja --port 11430 --parallel 1 --threads 6 --seed 4271 \
--ctx-size 65536 --cache-type-k q4_0 --cache-type-v q4_0 --reasoning-budget 512 \
--flash-attn on -ngl auto --fit on --fit-target 768 --fit-ctx 65536
```

Run `python3 bench.py --container NAME OUTPUT.json` once per configuration. Use automatic placement first. Then add `--n-cpu-moe 32 --moe-cache-mib 4096 --load-mode mmap`. Finally replace `mmap` with `dio`. The second configuration changes both expert placement and the cache budget, so the difference from automatic placement measures their combined effect. The last pair isolates the requested loading mode.

The first full request includes any deferred initialization after readiness. Warm full times average the next two requests with prompt reuse disabled. Repeated times are medians across three repeats with 327 of 331 input tokens reused. Every request generated 32 tokens. GPU readings are device totals after the last request. Memory peaks include container file cache and cover startup through the last request.

| Configuration | First full | Warm full | Repeat | GPU after | Peak container RAM | Model SSD reads through readiness | Model SSD reads after readiness |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Automatic](results/qwen4-standard.json) | 25.41 s | 1.68 s | 1.06 s | 11,652 MiB | 11.65 GiB | 13.79 GiB | 8.3 MiB |
| [4 GiB expert cache, mmap](results/qwen4-cache.json) | 41.25 s | 2.31 s | 1.11 s | 8,992 MiB | 7.73 GiB | 6.25 GiB | 4.99 GiB |
| [4 GiB expert cache, direct I/O](results/qwen4-dio.json) | 37.23 s | 2.44 s | 1.48 s | 9,006 MiB | 8.11 GiB | 10.61 GiB | 8.5 MiB |

**Use automatic placement for speed on this model.** The mmap configuration freed 2,660 MiB of GPU memory at the cost of 0.63 s per warm full request. This makes it worth considering when VRAM limits context or model size. The engine disabled Flash Attention over K/V rows in all three runs. These trials measured configuration outcomes without per-expert cache hit counters.

The mmap run had about 5 GiB of request-time reads, concentrated in the first request. Both GGUF descriptors had the direct I/O flag during the direct run. Recorded model-device reads after readiness were low in that run. The results show a larger-than-VRAM model running on the P100. They do not establish sustained SSD streaming per token or a speed advantage from direct I/O.

[Resource snapshots](results/qwen4-resources.json) use the serving container's cgroup v2 counters at readiness and completion. Subtract the model SSD's `io.stat` rbytes at those two points for request-phase reads. Per-request JSON reports all devices. Record `memory.peak`, `memory.swap.current`, anonymous and file bytes from `memory.stat`, and GPU memory via `nvidia-smi`. Sampled container swap was zero. Host file cache can be shared between containers, so the peaks measure charges to each container. Run order, one launch per configuration, and the small prompt limit generalization to long agent sessions.
