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
