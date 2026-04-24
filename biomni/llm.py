import os
from typing import TYPE_CHECKING, Literal, Optional

from langchain_core.language_models.chat_models import BaseChatModel

if TYPE_CHECKING:
    from biomni.config import BiomniConfig

SourceType = Literal["OpenAI", "AzureOpenAI", "Anthropic", "Ollama", "Gemini", "Bedrock", "Groq", "Custom"]
ALLOWED_SOURCES: set[str] = set(SourceType.__args__)


def get_llm(
    model: str | None = None,
    temperature: float | None = None,
    stop_sequences: list[str] | None = None,
    source: SourceType | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    config: Optional["BiomniConfig"] = None,
) -> BaseChatModel:
    """
    Get a language model instance based on the specified model name and source.
    This function supports models from OpenAI, Azure OpenAI, Anthropic, Ollama, Gemini, Bedrock, and custom model serving.
    Args:
        model (str): The model name to use
        temperature (float): Temperature setting for generation
        stop_sequences (list): Sequences that will stop generation
        source (str): Source provider: "OpenAI", "AzureOpenAI", "Anthropic", "Ollama", "Gemini", "Bedrock", or "Custom"
                      If None, will attempt to auto-detect from model name
        base_url (str): The base URL for custom model serving (e.g., "http://localhost:8000/v1"), default is None
        api_key (str): The API key for the custom llm
        config (BiomniConfig): Optional configuration object. If provided, unspecified parameters will use config values
    """
    # Use config values for any unspecified parameters
    if config is not None:
        if model is None:
            model = config.llm_model
        if temperature is None:
            temperature = config.temperature
        if source is None:
            source = config.source
        if base_url is None:
            base_url = config.base_url
        if api_key is None:
            api_key = config.api_key or "EMPTY"

    # Use defaults if still not specified
    if model is None:
        model = "claude-3-5-sonnet-20241022"
    if temperature is None:
        temperature = 0.7
    if api_key is None:
        api_key = "EMPTY"
    # Auto-detect source from model name if not specified
    if source is None:
        env_source = os.getenv("LLM_SOURCE")
        if env_source in ALLOWED_SOURCES:
            source = env_source
        else:
            if model[:7] == "claude-":
                source = "Anthropic"
            elif model[:7] == "gpt-oss":
                source = "Ollama"
            elif model[:4] == "gpt-":
                source = "OpenAI"
            elif model.startswith("azure-"):
                source = "AzureOpenAI"
            elif model[:7] == "gemini-":
                source = "Gemini"
            elif "groq" in model.lower():
                source = "Groq"
            elif base_url is not None:
                source = "Custom"
            elif "/" in model or any(
                name in model.lower()
                for name in [
                    "llama",
                    "mistral",
                    "qwen",
                    "gemma",
                    "phi",
                    "dolphin",
                    "orca",
                    "vicuna",
                    "deepseek",
                ]
            ):
                source = "Ollama"
            elif model.startswith(
                ("anthropic.claude-", "amazon.titan-", "meta.llama-", "mistral.", "cohere.", "ai21.", "us.")
            ):
                source = "Bedrock"
            else:
                raise ValueError("Unable to determine model source. Please specify 'source' parameter.")

    # Create appropriate model based on source
    if source == "OpenAI":
        try:
            from langchain_openai import ChatOpenAI
        except ImportError:
            raise ImportError(  # noqa: B904
                "langchain-openai package is required for OpenAI models. Install with: pip install langchain-openai"
            )
        # Newer OpenAI models (e.g., gpt-5-*) require the Responses API and may reject
        # legacy Chat Completions parameters like `stop`. Force Responses API when
        # using gpt-5 models to avoid 400 errors such as: "Unsupported parameter: 'stop'".
        use_responses = model.startswith("gpt-5")

        if use_responses:
            # Define a minimal subclass that drops the `stop` field when using the
            # Responses API, since certain models (gpt-5-*) reject it entirely.
            class _ChatOpenAIResponsesNoStop(ChatOpenAI):
                def _get_request_payload(self, input_, *, stop=None, **kwargs):  # type: ignore[override]
                    payload = super()._get_request_payload(input_, stop=stop, **kwargs)
                    try:
                        # If this call will use the Responses API, drop `stop` to avoid 400s.
                        if hasattr(self, "_use_responses_api") and self._use_responses_api(payload):  # type: ignore[attr-defined]
                            payload.pop("stop", None)
                            # Also drop temperature for gpt-5 models as they only support default value
                            payload.pop("temperature", None)
                    except Exception:
                        # Be conservative: if anything goes wrong, still remove `stop` and `temperature`.
                        payload.pop("stop", None)
                        payload.pop("temperature", None)
                    return payload

            return _ChatOpenAIResponsesNoStop(
                model=model,
                temperature=1,  # Set to default value for gpt-5, will be removed in payload
                stop_sequences=stop_sequences,
                use_responses_api=True,
                output_version="v0",
            )
        else:
            return ChatOpenAI(
                model=model,
                temperature=temperature,
                stop_sequences=stop_sequences,
            )

    elif source == "AzureOpenAI":
        try:
            from langchain_openai import AzureChatOpenAI
        except ImportError:
            raise ImportError(  # noqa: B904
                "langchain-openai package is required for Azure OpenAI models. Install with: pip install langchain-openai"
            )
        API_VERSION = "2024-12-01-preview"
        model = model.replace("azure-", "")
        return AzureChatOpenAI(
            openai_api_key=os.getenv("OPENAI_API_KEY"),
            azure_endpoint=os.getenv("OPENAI_ENDPOINT"),
            azure_deployment=model,
            openai_api_version=API_VERSION,
            temperature=temperature,
        )

    elif source == "Anthropic":
        try:
            from langchain_anthropic import ChatAnthropic
        except ImportError:
            raise ImportError(  # noqa: B904
                "langchain-anthropic package is required for Anthropic models. Install with: pip install langchain-anthropic"
            )

        # Ensure ANTHROPIC_API_KEY is loaded from bash_profile if not in environment
        if not os.environ.get("ANTHROPIC_API_KEY"):
            try:
                import subprocess

                result = subprocess.run(
                    ["bash", "-c", "source ~/.bash_profile 2>/dev/null && echo $ANTHROPIC_API_KEY"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if result.stdout.strip():
                    os.environ["ANTHROPIC_API_KEY"] = result.stdout.strip()
                    print("✓ Loaded ANTHROPIC_API_KEY from ~/.bash_profile")
            except Exception as e:
                print(f"Note: Could not load ANTHROPIC_API_KEY from bash_profile: {e}")

        return ChatAnthropic(
            model=model,
            temperature=temperature,
            max_tokens=8192,
            stop_sequences=stop_sequences,
        )

    elif source == "Gemini":
        # If you want to use ChatGoogleGenerativeAI, you need to pass the stop sequences upon invoking the model.
        # return ChatGoogleGenerativeAI(
        #     model=model,
        #     temperature=temperature,
        #     google_api_key=api_key,
        # )
        try:
            from langchain_openai import ChatOpenAI
        except ImportError:
            raise ImportError(  # noqa: B904
                "langchain-openai package is required for Gemini models. Install with: pip install langchain-openai"
            )
        return ChatOpenAI(
            model=model,
            temperature=temperature,
            api_key=os.getenv("GEMINI_API_KEY"),
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            stop_sequences=stop_sequences,
        )

    elif source == "Groq":
        try:
            from langchain_openai import ChatOpenAI
        except ImportError:
            raise ImportError(  # noqa: B904
                "langchain-openai package is required for Groq models. Install with: pip install langchain-openai"
            )
        return ChatOpenAI(
            model=model,
            temperature=temperature,
            api_key=os.getenv("GROQ_API_KEY"),
            base_url="https://api.groq.com/openai/v1",
            stop_sequences=stop_sequences,
        )

    elif source == "Ollama":
        try:
            from langchain_ollama import ChatOllama
        except ImportError:
            raise ImportError(  # noqa: B904
                "langchain-ollama package is required for Ollama models. Install with: pip install langchain-ollama"
            )
        return ChatOllama(
            model=model,
            temperature=temperature,
        )

    elif source == "Bedrock":
        try:
            from langchain_aws import ChatBedrock
        except ImportError:
            raise ImportError(  # noqa: B904
                "langchain-aws package is required for Bedrock models. Install with: pip install langchain-aws"
            )
        return ChatBedrock(
            model=model,
            temperature=temperature,
            stop_sequences=stop_sequences,
            region_name=os.getenv("AWS_REGION", "us-east-1"),
        )

    elif source == "Custom":
        try:
            from langchain_openai import ChatOpenAI
        except ImportError:
            raise ImportError(  # noqa: B904
                "langchain-openai package is required for custom models. Install with: pip install langchain-openai"
            )
        # Custom LLM serving such as SGLang. Must expose an openai compatible API.
        assert base_url is not None, "base_url must be provided for customly served LLMs"

        # llama.cpp with enable_thinking (reasoning models) has two constraints
        # that interact with Biomni's multi-turn generate→execute loop:
        #
        # Constraint 1 — no consecutive assistant messages:
        #   Biomni's execute node appends each code-execution result as an
        #   AIMessage (a1.py ~line 1551), so after one cycle the state is:
        #     [HumanMessage(query), AIMessage(<execute>), AIMessage(<observation>)]
        #   Sending this gives HTTP 400: "Cannot have 2 or more assistant
        #   messages at the end of the list."
        #
        # Constraint 2 — no assistant prefill when thinking is active:
        #   Even after merging the two AIMessages into one, the last message
        #   is still an AIMessage.  llama.cpp interprets a trailing assistant
        #   message as a prefill request (continue generating from here), which
        #   is incompatible with enable_thinking, giving HTTP 400:
        #   "Assistant response prefill is incompatible with enable_thinking."
        #
        # Root fix: convert observation AIMessages to HumanMessages BEFORE any
        # merging.  Observations are execution results — environment feedback —
        # not LLM outputs.  Representing them as user-role messages is
        # semantically correct (analogous to a tool-call response) and ensures
        # the conversation always ends with a user turn, which thinking mode
        # requires.  After conversion:
        #   [HumanMessage(query), AIMessage(<execute>), HumanMessage(<observation>)]
        # This is valid: strict alternation satisfied, ends with user turn,
        # no prefill attempted, thinking mode happy.
        #
        # The merge is kept as a safety net for any other edge-case where
        # consecutive AIMessages appear (e.g. parse-error retry loops).
        #
        # Both transformations apply only to the temporary list passed to the
        # API.  state["messages"] in the LangGraph AgentState is never modified.
        from langchain_core.messages import AIMessage as _AIMessage
        from langchain_core.messages import HumanMessage as _HumanMessage

        class _LlamaCppCompatChatOpenAI(ChatOpenAI):
            """ChatOpenAI subclass compatible with llama.cpp reasoning models.

            Applies two message-list transformations before each API call to
            satisfy llama.cpp's constraints when enable_thinking is active:

              1. _convert_observations_to_human(): converts AIMessages whose
                 entire content is a <observation>...</observation> block into
                 HumanMessages.  These are execute-node results, not LLM
                 outputs, so the role change is semantically correct and
                 ensures the list ends with a user turn.

              2. _merge_consecutive_ai(): collapses any remaining consecutive
                 AIMessages as a safety net (e.g. parse-error retry loops).
            """

            @staticmethod
            def _convert_observations_to_human(messages):
                """Convert execute-node observation AIMessages to HumanMessages.

                An observation AIMessage is identified by its content being
                exactly a <observation>...</observation> block — the format
                written by a1.py execute node line 1551:
                    observation = f"\\n<observation>{result}</observation>"
                    state["messages"].append(AIMessage(content=observation.strip()))

                Converting these to HumanMessages:
                  - Ends the conversation with a user turn (required for
                    enable_thinking — prevents the prefill error)
                  - Naturally prevents consecutive-AIMessage errors
                  - Is semantically correct: observations are tool/environment
                    responses, not model-generated text
                """
                result = []
                for msg in messages:
                    if isinstance(msg, _AIMessage):
                        content = msg.content if isinstance(msg.content, str) else str(msg.content)
                        stripped = content.strip()
                        # Detect a pure observation: starts and ends with the
                        # <observation> tag and contains no model-generated tags.
                        is_observation = (
                            stripped.startswith("<observation>")
                            and stripped.endswith("</observation>")
                            and "<execute>" not in stripped
                            and "<think>"   not in stripped
                            and "<solution>" not in stripped
                        )
                        if is_observation:
                            result.append(_HumanMessage(content=content))
                            continue
                    result.append(msg)
                return result

            @staticmethod
            def _merge_consecutive_ai(messages):
                """Safety net: collapse any remaining back-to-back AIMessages.

                Iterates left-to-right; if both the last buffer entry and the
                current message are AIMessages, their text content is joined
                with a double newline.  All other types pass through unchanged.
                """
                merged = []
                for msg in messages:
                    if (
                        merged
                        and isinstance(merged[-1], _AIMessage)
                        and isinstance(msg, _AIMessage)
                    ):
                        prev = merged[-1].content if isinstance(merged[-1].content, str) else str(merged[-1].content)
                        cur  = msg.content        if isinstance(msg.content,        str) else str(msg.content)
                        merged[-1] = _AIMessage(content=prev + "\n\n" + cur)
                    else:
                        merged.append(msg)
                return merged

            def _generate(self, messages, stop=None, run_manager=None, **kwargs):
                """Pre-process messages for llama.cpp compatibility."""
                messages = self._convert_observations_to_human(messages)
                messages = self._merge_consecutive_ai(messages)
                return super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)

        llm = _LlamaCppCompatChatOpenAI(
            model=model,
            temperature=temperature,
            max_tokens=8192,
            stop_sequences=stop_sequences,
            base_url=base_url,
            api_key=api_key,
        )
        return llm

    else:
        raise ValueError(
            f"Invalid source: {source}. Valid options are 'OpenAI', 'AzureOpenAI', 'Anthropic', 'Gemini', 'Groq', 'Bedrock', or 'Ollama'"
        )
