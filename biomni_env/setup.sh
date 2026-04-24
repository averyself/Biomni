#!/bin/bash

# GH / linux-aarch64 staged Biomni environment setup.
# Installs in smaller chunks to reduce conda solver memory pressure on Grace Hopper nodes.

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEFAULT_TOOLS_DIR="$(pwd)/biomni_tools"
TOOLS_DIR=""

echo -e "${YELLOW}=== Biomni GH Environment Setup ===${NC}"
echo -e "${BLUE}This staged installer is optimized for linux-aarch64 / Grace Hopper nodes.${NC}"

if ! command -v conda &> /dev/null && ! command -v micromamba &> /dev/null; then
    echo -e "${RED}Error: Conda is not installed or not in PATH.${NC}"
    exit 1
fi

if ! command -v conda &> /dev/null && command -v micromamba &> /dev/null; then
    conda() {
        micromamba "$@"
    }
    export -f conda
fi

handle_error() {
    local exit_code=$1
    local error_message=$2
    local optional=${3:-false}

    if [ $exit_code -ne 0 ]; then
        echo -e "${RED}Error: $error_message${NC}"
        if [ "$optional" = true ]; then
            echo -e "${YELLOW}Continuing with setup as this component is optional.${NC}"
            return 0
        fi

        if [ -z "$NON_INTERACTIVE" ]; then
            read -p "Continue with setup? (y/n) " -n 1 -r
            echo
            if [[ ! $REPLY =~ ^[Yy]$ ]]; then
                echo -e "${RED}Setup aborted.${NC}"
                exit 1
            fi
        else
            echo -e "${YELLOW}Non-interactive mode: continuing despite error.${NC}"
        fi
    fi

    return $exit_code
}

activate_env() {
    if command -v micromamba &> /dev/null; then
        eval "$("$MAMBA_EXE" shell hook --shell bash)"
        micromamba activate biomni_e1
    else
        eval "$(conda shell.bash hook)"
        conda activate biomni_e1
    fi
}

install_env_file() {
    local env_file=$1
    local description=$2
    local optional=${3:-false}

    echo -e "\n${BLUE}=== Installing $description ===${NC}"
    echo -e "${YELLOW}Installing $description from $env_file...${NC}"
    conda env update -n biomni_e1 -f "$env_file"
    handle_error $? "Failed to install $description." $optional

    if [ $? -eq 0 ]; then
        echo -e "${GREEN}Successfully installed $description!${NC}"
    fi
}

install_pip_requirements() {
    local requirements_file=$1
    local description=$2
    local optional=${3:-false}

    echo -e "\n${BLUE}=== Installing $description ===${NC}"
    echo -e "${YELLOW}Installing pip requirements from $requirements_file...${NC}"

    # Some GH environments expose NVIDIA HPC compilers by default; source builds
    # for Python extensions are usually more compatible with gcc/g++.
    if [ -z "$CC" ] && command -v gcc &> /dev/null; then
        export CC=gcc
    fi
    if [ -z "$CXX" ] && command -v g++ &> /dev/null; then
        export CXX=g++
    fi

    if [ -n "$CC" ] || [ -n "$CXX" ]; then
        echo -e "${YELLOW}Using C/C++ compilers for pip builds: CC=${CC:-unset} CXX=${CXX:-unset}${NC}"
    fi

    python -m pip install -r "$requirements_file"
    handle_error $? "Failed to install $description." $optional

    if [ $? -eq 0 ]; then
        echo -e "${GREEN}Successfully installed $description!${NC}"
    fi
}

install_cli_tools() {
    echo -e "\n${BLUE}=== Installing Command-Line Bioinformatics Tools ===${NC}"
    echo -e "${YELLOW}The upstream CLI installer contains x86-only downloads (for example PLINK2 and GCTA).${NC}"

    if [ -z "$NON_INTERACTIVE" ]; then
        read -p "Install optional CLI tools anyway? (y/n) " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            echo -e "${YELLOW}Skipping optional CLI tools on GH.${NC}"
            return 0
        fi
    else
        echo -e "${YELLOW}Non-interactive mode: skipping optional CLI tools on GH.${NC}"
        return 0
    fi

    if [ -z "$NON_INTERACTIVE" ]; then
        echo -e "${YELLOW}Where would you like to install the command-line tools?${NC}"
        echo -e "${BLUE}Default: $DEFAULT_TOOLS_DIR${NC}"
        read -p "Enter directory path (or press Enter for default): " user_tools_dir
    else
        user_tools_dir=""
    fi

    if [ -z "$user_tools_dir" ]; then
        TOOLS_DIR="$DEFAULT_TOOLS_DIR"
    else
        TOOLS_DIR="$user_tools_dir"
    fi

    export BIOMNI_TOOLS_DIR="$TOOLS_DIR"
    export BIOMNI_AUTO_INSTALL=1

    bash "$SCRIPT_DIR/install_cli_tools.sh"
    handle_error $? "Failed to install CLI tools." true

    unset BIOMNI_AUTO_INSTALL
    unset BIOMNI_TOOLS_DIR
}

main() {
    if [ "$(uname -s)" != "Linux" ] || [ "$(uname -m)" != "aarch64" ]; then
        echo -e "${YELLOW}Warning: this script is intended for Linux aarch64, but detected $(uname -s) $(uname -m).${NC}"
    fi

    echo -e "${YELLOW}Using staged GH files from:${NC} ${GREEN}$SCRIPT_DIR${NC}"

    echo -e "\n${YELLOW}Step 1: Creating base environment from environment.yml...${NC}"
    conda env create -n biomni_e1 -f "$SCRIPT_DIR/environment.yml"
    handle_error $? "Failed to create base conda environment."

    echo -e "\n${YELLOW}Step 2: Activating conda environment...${NC}"
    activate_env
    handle_error $? "Failed to activate biomni_e1 environment."

    echo -e "\n${YELLOW}Step 3: Configuring strict channel priority...${NC}"
    conda config --env --set channel_priority strict
    handle_error $? "Failed to set strict channel priority." true

    echo -e "\n${YELLOW}Step 4: Installing bio CLI and sequence packages...${NC}"
    install_env_file "$SCRIPT_DIR/bio_env_conda_bio_cli_gh.yml" "bio CLI GH conda packages"

    echo -e "\n${YELLOW}Step 5: Installing general science packages...${NC}"
    install_env_file "$SCRIPT_DIR/bio_env_conda_science_gh.yml" "science GH conda packages"

    echo -e "\n${YELLOW}Step 6: Installing heavy chemistry and structure packages...${NC}"
    install_env_file "$SCRIPT_DIR/bio_env_conda_heavy_cheminf_gh.yml" "heavy chemistry GH conda packages"

    echo -e "\n${YELLOW}Step 7: Installing heavy graph and imaging packages...${NC}"
    install_env_file "$SCRIPT_DIR/bio_env_conda_heavy_graph_gh.yml" "heavy graph GH conda packages"

    echo -e "\n${YELLOW}Step 8: Installing heavy data and indexing packages...${NC}"
    install_env_file "$SCRIPT_DIR/bio_env_conda_heavy_data_gh.yml" "heavy data GH conda packages"

    echo -e "\n${YELLOW}Step 9: Installing single-cell and ML packages...${NC}"
    install_env_file "$SCRIPT_DIR/bio_env_conda_singlecell_gh.yml" "single-cell GH conda packages"

    echo -e "\n${YELLOW}Step 10: Installing remaining pip packages...${NC}"
    install_pip_requirements "$SCRIPT_DIR/bio_env_pip_gh.txt" "GH pip packages"

    echo -e "\n${YELLOW}Step 11: Installing R packages...${NC}"
    install_env_file "$SCRIPT_DIR/r_packages.yml" "core R packages"

    echo -e "\n${YELLOW}Step 12: Installing additional R packages through R's package manager...${NC}"
    Rscript "$SCRIPT_DIR/install_r_packages.R"
    handle_error $? "Failed to install additional R packages." true

    echo -e "\n${YELLOW}Step 13: Installing optional command-line bioinformatics tools...${NC}"
    install_cli_tools

    echo -e "\n${GREEN}=== Biomni GH Setup Completed! ===${NC}"
    echo -e "Activate with: ${YELLOW}conda activate biomni_e1${NC}"
    echo -e "This staged setup keeps the environment close to Biomni while reducing solver memory pressure on GH."
}

main
