# Changelog

All changes relative to [snap-stanford/Biomni](https://github.com/snap-stanford/Biomni) (upstream).

This fork is optimized for **Linux aarch64 / NVIDIA Grace Hopper (GH200)** nodes (tested on TACC Vista). Changes fall into four themes: staged environment setup for aarch64, local llama.cpp inference support, model-agnostic web search, and agent robustness improvements.

---

## Files Added

                                     | File | Purpose |
|-------------------------------------------|----------------------------------------------------------------|
| `biomni_env/bio_env_conda_bio_cli_gh.yml` | Bio CLI tools and sequence utilities (BLAST, samtools, etc.) |
| `biomni_env/bio_env_conda_science_gh.yml` | General scientific computing (scipy, numpy, etc.) |
| `biomni_env/bio_env_conda_heavy_cheminf_gh.yml` | Chemistry and structural biology (RDKit, MDAnalysis, etc.) |
| `biomni_env/bio_env_conda_heavy_graph_gh.yml` | Graph and imaging packages (PyG, scikit-image, etc.) |
| `biomni_env/bio_env_conda_heavy_data_gh.yml` | Heavy data and indexing (faiss, annoy, etc.) |
| `biomni_env/bio_env_conda_singlecell_gh.yml` | Single-cell genomics and ML (scanpy, scvi-tools, etc.) |
| `biomni_env/bio_env_pip_gh.txt` | Remaining packages installed via pip after conda stages |

These seven files collectively replace the upstream monolithic `bio_env.yml`. Installing in smaller batches reduces peak memory pressure on the conda solver, which reliably OOMs on GH200 nodes when resolving the full environment in one pass.

---

## Files Removed

| File | Reason |
|------|--------|
| `biomni_env/bio_env.yml` | Replaced by the six staged conda files above |

---

## Files Modified

### `biomni_env/setup.sh`

Complete rewrite. Upstream installs in 5 steps using the monolithic `bio_env.yml`. This version:
- Runs a 13-step staged install using the individual conda and pip files
- Detects and prefers `gcc`/`g++` over NVIDIA HPC compilers for pip source builds
- Wraps micromamba and conda under a unified interface
- Warns if not running on Linux aarch64
- Marks x86-only CLI tools (PLINK2, GCTA, muscle) as optional and skips them by default in non-interactive mode

### `biomni_env/README.md`

Rewrote to reflect staged setup. Key changes:
- Fork note at top explaining GH200 optimization rationale
- Updated clone URL to fork
- Step (b) updated to describe the 13-step staged process, time/disk expectations, and aarch64 caveats
- Step (c) corrected: removed stale reference to `bio_env.yml` (no longer exists in this fork)
- New "Staged environment files" section with a table documenting all seven files and their contents
- Notes that a failed stage can be retried in isolation without restarting the full install

### `biomni/llm.py`

Added `_LlamaCppCompatChatOpenAI`, a `ChatOpenAI` subclass that resolves two constraints imposed by llama.cpp when `enable_thinking` (reasoning mode) is active:

1. **No consecutive AIMessages** — llama.cpp rejects requests where two assistant turns appear back-to-back. Biomni's execute node appends each code-execution result as an `AIMessage`, producing `[..., AIMessage(<execute>), AIMessage(<observation>)]` after tool use.
2. **No assistant prefill** — when thinking is enabled, the conversation must end on a user turn.

The subclass overrides `_generate()` and applies two transformations to the message list before each API call (without mutating `state["messages"]` in LangGraph):

- `_convert_observations_to_human()`: detects `<observation>...</observation>` AIMessages and converts them to HumanMessages, which is semantically correct (observations are environment responses, not model outputs) and satisfies both constraints above.
- `_merge_consecutive_ai()`: safety net that collapses any remaining back-to-back AIMessages by concatenating their content, handling edge cases like parse-error retry loops.

### `biomni/tool/literature.py`

Replaced `advanced_web_search_claude()` with `web_search()`.

- **Upstream** `advanced_web_search_claude()`: used the Anthropic SDK (`anthropic.Anthropic`) with the `web_search_20250305` built-in tool, requiring a Claude model and `ANTHROPIC_API_KEY`.
- **Fork** `web_search(query, max_results=3)`: model-agnostic two-tier fallback:
  1. Tavily API if `TAVILY_API_KEY` is set in the environment
  2. `googlesearch` + `requests` scraper (no API key required)

The upstream function is preserved as a commented-out block for reference.

### `biomni/tool/tool_description/literature.py`

Updated the tool descriptor to match the new function:
- `advanced_web_search_claude` descriptor commented out
- New `web_search` descriptor added with updated parameters: `max_results` (int, default 3) replacing the old `max_searches` / `max_retries` pair
- Description updated to note the Tavily + googlesearch fallback and removal of the Anthropic dependency

### `biomni/agent/a1.py`

Two changes:

1. **Web search call** (system prompt, ~line 1155): `advanced_web_search_claude()` → `web_search()` to match the replacement in `literature.py`.

2. **Scaffolding-level error handling** (~lines 1477–1569): the entire code-execution block in the execute node is wrapped in an outer `try/except`. The inner handlers in `run_with_timeout()` and `run_python_repl()` already catch errors in user-generated code; this outer layer catches failures at the framework level (e.g., regex parse errors, internal state updates) and returns a clean error string rather than propagating a raw Python traceback into the LLM context window.

### `biomni/env_desc.py` and `biomni/env_desc_cm.py`

Four CLI tool descriptors commented out in both files:
- `muscle` — upstream binary is `muscle-linux-x86.v5.3` (x86 only)
- `plink` — upstream binary is `plink2_linux_avx2_*.zip` (AVX2 = x86 SIMD only)
- `plink2` — same binary as above
- `gcta64` — upstream binary is `gcta-*-linux-kernel-3-x86_64.zip` (x86 only)

Commenting these out removes them from the agent's tool context so it does not attempt to invoke binaries that are not present on aarch64.

### `biomni/know_how/sgRNA_design_guide.md`

- Section heading "Method 2: Advanced Web Search" → "Method 2: Web Search"
- Import and example code updated from `advanced_web_search_claude` to `web_search`
- Original lines preserved as HTML comments for reference

### `README.md`

Four additions to the upstream README:

1. **Fork note** at top: one-paragraph summary of optimization target and key changes, with link to `biomni_env/README.md`
2. **Installation**: `pip install biomni --upgrade` replaced with `pip install -e .` so fork-specific patches (llm.py compat layer, web search, env_desc changes) are active
3. **Data Lake Directory Structure** section: documents that the `path` argument to `A1()` is the parent of `biomni_data/`, not the data lake itself; shows the `data_lake/` + `benchmark/` layout; explains that existing files are skipped on re-download; documents `expected_data_lake_files=[]` for air-gapped nodes; documents the `BIOMNI_DATA_PATH` env var
4. **llama.cpp alternative** subsection under Biomni-R0: server startup command, `default_config` patch to route internal database calls to the local server, and a note that no `ANTHROPIC_API_KEY` is required when running fully locally
