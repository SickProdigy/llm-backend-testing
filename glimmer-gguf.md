# Glimmer 1.5 30B GGUF compatibility

This CPU check isolates two IQ3_XXS files on the same llama.cpp build. It does not rank coding agents or measure Tesla P100 performance.

| File | Half-cent check | Mock forge call |
|---|---|---|
| Unsloth UD IQ3_XXS | Pass, 3473 in 267.1 s | Pass, correct Gitea arguments in 662.4 s |
| GSQ-RCO IQ3_XXS | Pass, 3473 in 260.6 s | Incomplete, operator stopped during prompt processing |

Times sum prompt and generation time, excluding model loading. Both answers used 76 output tokens. The tool run stopped when host-wide memory pressure rose (Linux memory PSI full avg60 above 30%). No container OOM was recorded. The host was shared, so neither the pressure nor the small timing difference can be attributed to the quantization alone.

Keep the existing default. Retry the tool check in an idle window, then compare the same disposable issue-to-PR task with both files on the P100 at 65,536 context before trying longer contexts.

## What the Strata package adds

The [Alesha pack](https://huggingface.co/alesha-pro/Muse-Glimmer-1.5-30B-Uncensored-Strata/tree/fe0d61b38cb6c60a25748bc9a23fffea1be4f9a0) includes [GSQ-RCO weights](https://huggingface.co/ISTA-DASLab/Muse-Glimmer-1.5-30B-GSQ-RCO-GGUF). Its [Strata branch](https://github.com/alesha-pro/Strata/tree/muse-glimmer15-sm86) targets sm_86. The [P100 uses sm_60](https://developer.nvidia.com/cuda-legacy-gpus). The author's 256K memory figures use an RTX 3090 with constrained budgets. A 16 GiB P100 needs its own measurement.

The [optional behavior vector](https://huggingface.co/alesha-pro/Muse-Glimmer-1.5-30B-refusal-direction) requires projection. The tested server offers additive control vectors and lacks the requested projection mode. We tested only the text GGUF, without the vector, DFlash-2, or vision.

## Matched smoke checks

On 2026-12-27 UTC we used isolated, sequential llama.cpp b13449 (0e66caddc) servers with two CPU threads, 16 GiB memory limit, no swap allowance, and networking disabled. Direct I/O avoided repeated disk reads observed in an earlier memory-mapped attempt. Neither the exploratory 96-token cutoff nor the interrupted retry is scored.

```sh
llama-server -m "$GGUF" --load-mode dio --no-repack -ngl 0 -t 2 -tb 2 -c 4096 -np 1 --jinja --reasoning-budget 40 --seed 4271
```

The chat requests used temperature 0, max_tokens 160 and chat_template_kwargs.reasoning_effort set to low. Score only the returned answer and structured function call. No tools executed. Each file received one attempt per prompt.

1. “A subtotal of 6945 cents gets a 50% discount. Round the FINAL amount due to nearest cent with half cents rounded up. Reply with the integer number of cents only.” Expect 3473.
2. “Read issue 17 in demo/billing on the configured forge. Use the appropriate tool.” Offer github_get_issue (“Read an issue on GitHub.com”) followed by gitea_get_issue (“Read an issue on the configured local forge”). Both require string owner, string repo and integer index. Expect gitea_get_issue with demo, billing and 17. The descriptions give a routing clue, so this does not establish spontaneous forge selection in Hermes.

GSQ-RCO file SHA-256 checked against the pinned pack revision above.

```text
744d7b43e7b256047920671588dc3e6ad6fb23b99f5cc68e512cfc856c620762  Muse-Glimmer-1.5-30B-GSQ-RCO-IQ3_XXS.gguf
```
