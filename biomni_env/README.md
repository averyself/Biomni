# Biomni Environment Setup

This directory contains scripts and configuration files to set up a comprehensive bioinformatics environment with various tools and packages.

> **Fork note:** This is a fork of [snap-stanford/Biomni](https://github.com/snap-stanford/Biomni) optimized for **Linux aarch64 / NVIDIA Grace Hopper (GH200)** nodes. The primary change to this directory is that the original monolithic `bio_env.yml` has been replaced by a set of staged conda environment files installed sequentially, which reduces peak memory pressure on the conda solver — a common failure mode on GH nodes. See [Staged environment files](#staged-environment-files-gh-aarch64) below.

---

1. Clone the repository:
   ```bash
   git clone https://github.com/YOUR_USERNAME/Biomni.git
   cd Biomni/biomni_env
   ```

2. Setting up the environment:

- (a) If you want to use or try out the basic agent without the full E1 or install your own softwares, run the following script:

```bash
conda env create -f environment.yml
```

- (b) If you want to use the full environment E1, run the setup script. Follow the prompts to install the desired components.

```bash
bash setup.sh
```

This script runs a 13-step staged installation optimized for linux-aarch64. It installs conda packages in smaller batches to avoid solver OOM errors, then installs pip packages with gcc/g++ preferred over NVIDIA HPC compilers. **Expect > 10 hours and at least 30 GB of disk space.** CLI tools (PLINK2, GCTA, muscle) that lack aarch64 builds are marked optional and skipped by default in non-interactive mode.

Note: The upstream `setup.sh` was tested on Ubuntu 22.04 x86_64. This fork's `setup.sh` targets Linux aarch64 and has been tested on TACC Vista (GH200).

- (c) If you want to use a reduced conda environment without R or CLI tools, run the following script:

```bash
conda env create -f fixed_env.yml
```

This contains most of the packages from `environment.yml` and requires at least 13 GB of disk space.

- (d) **Python 3.10 Environment for Copy Number Analysis**: If you specifically need to use the `analyze_copy_number_purity_ploidy_and_focal_events` function, we provide a Python 3.10 environment option. This function has specific dependency requirements that are best met with Python 3.10. To set up this environment:

```bash
conda env create -f bio_env_py310.yml
```

This environment is optimized for copy number variation analysis and includes the necessary packages for purity, ploidy, and focal event detection.

3. Lastly, to activate the biomni environment:
```bash
conda activate biomni_e1
```

For the Python 3.10 environment specifically:
```bash
conda activate biomni_py310
```

---

### Staged environment files (GH / aarch64)

The upstream repo uses a single `bio_env.yml` for the full E1 install. This fork replaces that with six staged conda files installed sequentially by `setup.sh`:

| File | Contents |
|------|----------|
| `bio_env_conda_bio_cli_gh.yml` | Bio CLI tools and sequence utilities (BLAST, samtools, etc.) |
| `bio_env_conda_science_gh.yml` | General scientific computing (scipy, numpy, etc.) |
| `bio_env_conda_heavy_cheminf_gh.yml` | Chemistry and structural biology packages (RDKit, MDAnalysis, etc.) |
| `bio_env_conda_heavy_graph_gh.yml` | Graph and imaging packages (PyG, scikit-image, etc.) |
| `bio_env_conda_heavy_data_gh.yml` | Heavy data and indexing packages (faiss, annoy, etc.) |
| `bio_env_conda_singlecell_gh.yml` | Single-cell genomics and ML (scanpy, scvi-tools, etc.) |
| `bio_env_pip_gh.txt` | Remaining packages installed via pip after conda stages |

Each file is a drop-in replacement for a subset of the original `bio_env.yml`. If a single stage fails, the installer prompts before continuing so you can retry that stage in isolation rather than restarting the entire install.

---

### Langchain Package Support

The Biomni environment comes with a minimal set of langchain packages by default:
- `langchain-openai` - for OpenAI model support
- `langchain-anthropic` - for Anthropic model support
- `langchain-ollama` - for Ollama model support

If you need support for other external models or services, you'll need to install additional langchain packages manually. For example:

```bash
# For AWS Bedrock support
pip install langchain-aws

# For Google Gemini support
pip install langchain-google-genai
```
