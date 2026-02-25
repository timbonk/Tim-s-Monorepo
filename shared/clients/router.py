import asyncio
import os

from litellm import Router
from shared.utils.vault import get_secret
from shared.enums import Models


# Provider credentials pulled from our secret store
os.environ["OPENAI_API_KEY"] = get_secret("OPENAI_API_KEY")
os.environ["ANTHROPIC_API_KEY"] = get_secret("ANTHROPIC_API_KEY")
os.environ["AZURE_API_BASE"] = get_secret("AZURE_API_BASE")
os.environ["AZURE_API_KEY"] = get_secret("AZURE_API_KEY")
os.environ["AZURE_API_VERSION"] = get_secret("AZURE_API_VERSION")
os.environ["GEMINI_API_KEY"] = get_secret("GEMINI_API_KEY")
os.environ["BASETEN_API_BASE"] = get_secret("BASETEN_API_BASE")
os.environ["BASETEN_API_KEY"] = get_secret("BASETEN_API_KEY")
os.environ["VOYAGE_API_KEY"] = get_secret("VOYAGE_API_KEY")
os.environ["COHERE_API_KEY"] = get_secret("COHERE_API_KEY")

# Optional AWS creds for Bedrock – read from environment
aws_access_key_id = os.getenv("AWS_ACCESS_KEY_ID")
aws_secret_access_key = os.getenv("AWS_SECRET_ACCESS_KEY")
aws_region_name = os.getenv("AWS_REGION_NAME", "us-east-1")

model_list = [
    # ---- OpenAI chat / reasoning ----
    {
        "model_name": Models.O3,
        "litellm_params": {
            "model": Models.O3.get_litellm_model_name(),
            "api_key": os.getenv("OPENAI_API_KEY"),
        }
    },
    {
        "model_name": Models.O3_MINI,
        "litellm_params": {
            "model": Models.O3_MINI.get_litellm_model_name(),
            "api_key": os.getenv("OPENAI_API_KEY"),
        }
    },
    {
        "model_name": Models.O4_MINI,
        "litellm_params": {
            "model": Models.O4_MINI.get_litellm_model_name(),
            "api_key": os.getenv("OPENAI_API_KEY"),
        }
    },
    {
        "model_name": Models.GPT_5,
        "litellm_params": {
            "model": Models.GPT_5.get_litellm_model_name(),
            "api_key": os.getenv("OPENAI_API_KEY"),
        }
    },
    {
        "model_name": "azure/gpt-5-high",
        "litellm_params": {
            "model": "azure/gpt-5",
            "base_model": "gpt-5",
            "api_key": os.getenv("AZURE_API_KEY"),
            "api_version": os.getenv("AZURE_API_VERSION"),
            "api_base": os.getenv("AZURE_API_BASE"),
        }
    },
    {
        "model_name": Models.AZURE_GPT_5,
        "litellm_params": {
            "model": Models.AZURE_GPT_5.get_litellm_model_name(),
            "base_model": Models.GPT_5.value,
            "api_key": os.getenv("AZURE_API_KEY"),
            "api_version": os.getenv("AZURE_API_VERSION"),
            "api_base": os.getenv("AZURE_API_BASE"),
        }
    },
    {
        "model_name": "azure/gpt-5.1",
        "litellm_params": {
            "model": "azure/gpt-5.1",
            "base_model": "gpt-5.1",
            "api_key": os.getenv("AZURE_API_KEY"),
            "api_version": os.getenv("AZURE_API_VERSION"),
            "api_base": os.getenv("AZURE_API_BASE"),
        }
    },
    {
        "model_name": Models.GPT_5_MINI,
        "litellm_params": {
            "model": Models.GPT_5_MINI.get_litellm_model_name(),
            "api_key": os.getenv("OPENAI_API_KEY"),
        }
    },
    {
        "model_name": Models.AZURE_GPT_5_MINI,
        "litellm_params": {
            "model": Models.AZURE_GPT_5_MINI.get_litellm_model_name(),
            "base_model": Models.GPT_5_MINI.value,
            "api_key": os.getenv("AZURE_API_KEY"),
            "api_version": os.getenv("AZURE_API_VERSION"),
            "api_base": os.getenv("AZURE_API_BASE"),
        }
    },
    {
        "model_name": Models.GPT_5_NANO,
        "litellm_params": {
            "model": Models.GPT_5_NANO.get_litellm_model_name(),
            "api_key": os.getenv("OPENAI_API_KEY"),
        }
    },
    {
        "model_name": Models.AZURE_GPT_5_NANO,
        "litellm_params": {
            "model": Models.AZURE_GPT_5_NANO.get_litellm_model_name(),
            "base_model": Models.GPT_5_NANO.value,
            "api_key": os.getenv("AZURE_API_KEY"),
            "api_version": os.getenv("AZURE_API_VERSION"),
            "api_base": os.getenv("AZURE_API_BASE"),
        }
    },
    {
        "model_name": Models.GPT_5_1,
        "litellm_params": {
            "model": Models.GPT_5_1.get_litellm_model_name(),
            "api_key": os.getenv("OPENAI_API_KEY"),
        }
    },
    {
        "model_name": Models.GPT_5_1_PRIORITY,
        "litellm_params": {
            "model": Models.GPT_5_1.get_litellm_model_name(),
            "api_key": os.getenv("OPENAI_API_KEY"),
            "service_tier": "priority"
        }
    },
    {
        "model_name": Models.GPT_5_2,
        "litellm_params": {
            "model": Models.GPT_5_2.get_litellm_model_name(),
            "api_key": os.getenv("OPENAI_API_KEY"),
        }
    },
    {
        "model_name": Models.GPT_5_2_PRIORITY,
        "litellm_params": {
            "model": Models.GPT_5_2.get_litellm_model_name(),
            "api_key": os.getenv("OPENAI_API_KEY"),
            "service_tier": "priority",
        }
    },
    {
        "model_name": Models.GPT_4O_MINI,
        "litellm_params": {
            "model": Models.GPT_4O_MINI.get_litellm_model_name(),
            "api_key": os.getenv("OPENAI_API_KEY"),
        }
    },
    {
        "model_name": Models.AZURE_GPT_4O,
        "litellm_params": {
            "model": Models.AZURE_GPT_4O.get_litellm_model_name(),
            "base_model": Models.GPT_4O.value,
            "api_key": os.getenv("AZURE_API_KEY"),
            "api_version": os.getenv("AZURE_API_VERSION"),
            "api_base": os.getenv("AZURE_API_BASE")
        }
    },
    {
        "model_name": Models.GPT_4O,
        "litellm_params": {
            "model": Models.GPT_4O.get_litellm_model_name(),
            "api_key": os.getenv("OPENAI_API_KEY"),
        }
    },
    {
        "model_name": "azure/gpt-4o-mini",
        "litellm_params": {
            "model": "azure/gpt-4o-mini",
            "base_model": Models.GPT_4O_MINI.value,
            "api_key": os.getenv("AZURE_API_KEY"),
            "api_version": os.getenv("AZURE_API_VERSION"),
            "api_base": os.getenv("AZURE_API_BASE")
        }
    },
    {
        "model_name": Models.GPT_4_1,
        "litellm_params": {
            "model": Models.GPT_4_1.get_litellm_model_name(),
            "api_key": os.getenv("OPENAI_API_KEY"),
        }
    },
    {
        "model_name": Models.GPT_4_1_MINI,
        "litellm_params": {
            "model": Models.GPT_4_1_MINI.get_litellm_model_name(),
            "api_key": os.getenv("OPENAI_API_KEY"),
        }
    },
    {
        "model_name": Models.GPT_4_1_MINI_PRIORITY,
        "litellm_params": {
            "model": Models.GPT_4_1_MINI.get_litellm_model_name(),
            "api_key": os.getenv("OPENAI_API_KEY"),
            "service_tier": "priority",
        }
    },
    {
        "model_name": Models.GPT_4_1_PRIORITY,
        "litellm_params": {
            "model": Models.GPT_4_1.get_litellm_model_name(),
            "api_key": os.getenv("OPENAI_API_KEY"),
            "service_tier": "priority",
        }
    },
    {
        "model_name": Models.GPT_4_1_NANO,
        "litellm_params": {
            "model": Models.GPT_4_1_NANO.get_litellm_model_name(),
            "api_key": os.getenv("OPENAI_API_KEY"),
        }
    },

    # Azure mirrors for gpt-4.1 family (used for hedging)
    {
        "model_name": Models.AZURE_GPT_4_1,
        "litellm_params": {
            "model": Models.AZURE_GPT_4_1.get_litellm_model_name(),
            "base_model": Models.GPT_4_1.value,
            "api_key": os.getenv("AZURE_API_KEY"),
            "api_version": os.getenv("AZURE_API_VERSION"),
            "api_base": os.getenv("AZURE_API_BASE"),
        },
    },
    {
        "model_name": Models.AZURE_GPT_4_1_MINI,
        "litellm_params": {
            "model": Models.AZURE_GPT_4_1_MINI.get_litellm_model_name(),
            "base_model": Models.GPT_4_1_MINI.value,
            "api_key": os.getenv("AZURE_API_KEY"),
            "api_version": os.getenv("AZURE_API_VERSION"),
            "api_base": os.getenv("AZURE_API_BASE"),
        },
    },
    {
        "model_name": Models.AZURE_GPT_4_1_NANO,
        "litellm_params": {
            "model": Models.AZURE_GPT_4_1_NANO.get_litellm_model_name(),
            "base_model": Models.GPT_4_1_NANO.value,
            "api_key": os.getenv("AZURE_API_KEY"),
            "api_version": os.getenv("AZURE_API_VERSION"),
            "api_base": os.getenv("AZURE_API_BASE"),
        },
    },

    # ---- Anthropic / Bedrock ----
    # bedrock is default for claude 3.5
    {
        "model_name": Models.CLAUDE_3_5_SONNET,
        "litellm_params": {
            "model": "bedrock/us.anthropic.claude-3-5-sonnet-20241022-v2:0",
            "aws_access_key_id": aws_access_key_id,
            "aws_secret_access_key": aws_secret_access_key,
        }
    },
    {
        "model_name": "anthropic/claude-3-5-sonnet-latest",
        "litellm_params": {
            "model": "anthropic/claude-3-5-sonnet-latest",
            "api_key": os.getenv("ANTHROPIC_API_KEY"),
        }
    },
    # claude 3.7 sonnet default is anthropic because bedrock doesnt support prompt caching yet for us
    {
        "model_name": Models.CLAUDE_3_7_SONNET,
        "litellm_params": {
            "model": Models.CLAUDE_3_7_SONNET.get_litellm_model_name(),
            "api_key": os.getenv("ANTHROPIC_API_KEY"),
        }
    },
    {
        "model_name": Models.CLAUDE_3_7_SONNET_BEDROCK,
        "litellm_params": {
            "model": Models.CLAUDE_3_7_SONNET_BEDROCK.get_litellm_model_name(),
            "aws_access_key_id": aws_access_key_id,
            "aws_secret_access_key": aws_secret_access_key,
            "aws_region_name": aws_region_name,
        }
    },
    {
        "model_name": "bedrock/claude-3-7-sonnet",
        "litellm_params": {
            "model": Models.CLAUDE_3_7_SONNET_BEDROCK.get_litellm_model_name(),
            "aws_access_key_id": aws_access_key_id,
            "aws_secret_access_key": aws_secret_access_key,
            "aws_region_name": "us-east-1",
        }
    },
    {
        "model_name": Models.CLAUDE_4_OPUS,
        "litellm_params": {
            "model": "anthropic/claude-opus-4-20250514",
            "api_key": os.getenv("ANTHROPIC_API_KEY"),
        }
    },
    {
        "model_name": Models.CLAUDE_4_SONNET,
        "litellm_params": {
            "model": "anthropic/claude-sonnet-4-20250514",
            "api_key": os.getenv("ANTHROPIC_API_KEY"),
        }
    },
    {
        "model_name": Models.CLAUDE_4_5_SONNET,
        "litellm_params": {
            "model": "anthropic/claude-sonnet-4-5-20250929",
            "api_key": os.getenv("ANTHROPIC_API_KEY"),
        }
    },
    {
        "model_name": Models.CLAUDE_4_5_OPUS,
        "litellm_params": {
            "model": "anthropic/claude-opus-4-5-20251101",
            "api_key": os.getenv("ANTHROPIC_API_KEY"),
        }
    },
    {
        "model_name": Models.CLAUDE_4_5_HAIKU,
        "litellm_params": {
            "model": "anthropic/claude-haiku-4-5-20251001",
            "api_key": os.getenv("ANTHROPIC_API_KEY"),
        }
    },
    # Litmus uses simple model names from litmus/base_agent_config.py
    {
        "model_name": "claude-4-5-opus",
        "litellm_params": {
            "model": "anthropic/claude-opus-4-5-20251101",
            "api_key": os.getenv("ANTHROPIC_API_KEY"),
        }
    },

    # ---- Google Gemini ----
    {
        "model_name": Models.GEMINI_2_0_FLASH,
        "litellm_params": {
            "model": Models.GEMINI_2_0_FLASH.get_litellm_model_name(),
            "api_key": os.getenv("GEMINI_API_KEY"),
        }
    },
    {
        "model_name": "gemini-2.0-flash-lite",
        "litellm_params": {
            "model": "gemini/gemini-2.0-flash-lite",
            "api_key": os.getenv("GEMINI_API_KEY"),
        }
    },
    {
        "model_name": Models.GEMINI_2_5_PRO,
        "litellm_params": {
            "model": Models.GEMINI_2_5_PRO.get_litellm_model_name(),
            "api_key": os.getenv("GEMINI_API_KEY"),
        }
    },
    {
        "model_name": Models.GEMINI_2_5_PRO_03_25,
        "litellm_params": {
            "model": Models.GEMINI_2_5_PRO_03_25.get_litellm_model_name(),
            "api_key": os.getenv("GEMINI_API_KEY"),
        }
    },
    {
        "model_name": Models.GEMINI_2_5_PRO_05_06,
        "litellm_params": {
            "model": Models.GEMINI_2_5_PRO_05_06.get_litellm_model_name(),
            "api_key": os.getenv("GEMINI_API_KEY"),
        }
    },
    {
        "model_name": Models.GEMINI_2_5_FLASH,
        "litellm_params": {
            "model": Models.GEMINI_2_5_FLASH.get_litellm_model_name(),
            "api_key": os.getenv("GEMINI_API_KEY"),
        }
    },
    # Voice-only models
    {
        "model_name": "qwen3-8b-scenario-classifier",
        "litellm_params": {
            "model": "baseten/llm",
            "api_base": os.getenv("BASETEN_API_BASE"),
            "api_key": os.getenv("BASETEN_API_KEY"),
            "chat_template_kwargs": {"enable_thinking": False},
            "lora_request": {
                "lora_name": "qwen3-8B-fp8-LoRA",
                "lora_int_id": 0,
                "lora_path": "./model_repo/loras/qwen3-8B-fp8-LoRA"
            },
            "max_tokens": 128,
        }
    }
]

# Consolidated fallbacks - merged from both routers using union approach
FALLBACKS = [
    {Models.GPT_5: [Models.AZURE_GPT_5, Models.GPT_4O, Models.AZURE_GPT_4O]},
    {Models.GPT_5_MINI: [Models.AZURE_GPT_5_MINI, Models.GPT_4O_MINI, Models.AZURE_GPT_4O]},
    {Models.GPT_5_NANO: [Models.AZURE_GPT_5_NANO, Models.GPT_4_1_NANO, Models.AZURE_GPT_4_1_NANO]},
    {Models.GPT_5_1: [Models.GPT_5, "azure/gpt-5.1", Models.AZURE_GPT_4_1]},
    {Models.GPT_5_1_PRIORITY: [Models.GPT_5_1, "azure/gpt-5.1"]},
    {Models.GPT_5_2: [Models.GPT_5_1, Models.GPT_5, Models.AZURE_GPT_5, Models.GPT_4O, Models.AZURE_GPT_4O]},
    {Models.GPT_5_2_PRIORITY: [Models.GPT_5_1, Models.GPT_5, Models.AZURE_GPT_5, Models.GPT_4O, Models.AZURE_GPT_4O]},
    {Models.CLAUDE_3_5_SONNET: ["anthropic/claude-3-5-sonnet-latest", Models.CLAUDE_4_SONNET, Models.CLAUDE_3_7_SONNET_BEDROCK]},
    {Models.CLAUDE_3_7_SONNET: ["bedrock/claude-3-7-sonnet"]},
    {Models.CLAUDE_3_7_SONNET_BEDROCK: [Models.CLAUDE_4_SONNET]},
    {Models.O3: [Models.O4_MINI, Models.GPT_4O]},
    {Models.O3_MINI: [Models.O4_MINI, Models.GPT_4O_MINI]},
    {Models.O4_MINI: [Models.GPT_4O_MINI, Models.AZURE_GPT_4O]},
    {Models.GPT_4O_MINI: ["azure/gpt-4o-mini", Models.AZURE_GPT_4O]},
    {Models.GPT_4O: [Models.AZURE_GPT_4O]},
    {Models.GPT_4_1: [Models.AZURE_GPT_4_1, Models.GPT_4O]},
    {Models.GPT_4_1_PRIORITY: [Models.GPT_4_1, Models.AZURE_GPT_4_1, Models.GPT_4O]},
    {Models.GPT_4_1_MINI_PRIORITY: [Models.GPT_4_1_MINI, Models.AZURE_GPT_4_1_MINI, Models.GPT_4O]},
    {Models.GPT_4_1_MINI: [Models.AZURE_GPT_4_1_MINI, Models.GPT_4O]},
    {Models.GPT_4_1_NANO: [Models.AZURE_GPT_4_1_NANO, Models.GPT_4O]},
    {Models.CLAUDE_4_OPUS: [Models.CLAUDE_3_7_SONNET]},
    {Models.CLAUDE_4_SONNET: [Models.CLAUDE_3_7_SONNET_BEDROCK]},
    {Models.CLAUDE_4_5_SONNET: [Models.CLAUDE_4_SONNET, Models.CLAUDE_3_7_SONNET_BEDROCK]},
    {Models.CLAUDE_4_5_OPUS: [Models.CLAUDE_4_5_SONNET, Models.CLAUDE_4_SONNET]},
    {Models.CLAUDE_4_5_HAIKU: [Models.CLAUDE_4_5_SONNET, Models.CLAUDE_4_SONNET]},
    {"claude-4-5-opus": [Models.CLAUDE_4_5_SONNET, Models.CLAUDE_4_SONNET]},
    {Models.GEMINI_2_0_FLASH: [Models.GPT_4O]},
    {"gemini-2.0-flash-lite": [Models.GEMINI_2_0_FLASH]},
    {Models.GEMINI_2_5_PRO: [Models.GEMINI_2_5_FLASH, Models.GEMINI_2_0_FLASH, Models.GPT_4O]},
    {Models.GEMINI_2_5_PRO_05_06: [Models.GEMINI_2_0_FLASH, Models.GPT_4O]},
    {Models.GEMINI_2_5_FLASH: [Models.GEMINI_2_0_FLASH, Models.GPT_4O]},
    {"qwen3-8b-scenario-classifier": [Models.GPT_4_1_MINI_PRIORITY]},
]

# Define SUPPORTED_MODELS after model_list is defined
SUPPORTED_MODELS = [model["model_name"] for model in model_list]

# Unified router for both chat and voice
# Verbosity is now configured at runtime via ModelConfig, not at router level
router = Router(
    model_list=model_list, 
    fallbacks=FALLBACKS, 
    content_policy_fallbacks=FALLBACKS,
    timeout=120  # global timeout for all requests
)


async def test_router():
    """
    Test function that tests the router with all models.
    """
    print("\n=== Testing Router ===")
    
    test_models = [
        "gpt-4o",
        "gpt-4o-mini",
        "claude-3-5-sonnet",
        "claude-3-7-sonnet",
        "gpt-4.1",
        "claude-4-opus",
        "claude-4-sonnet",
        "qwen3-8b-scenario-classifier",
    ]
    
    for model_name in test_models:
        try:
            print(f"\nTesting router with {model_name}...")
            response = await router.acompletion(
                model=model_name,
                messages=[{"role": "user", "content": "Hello, world!"}]
            )
            print(f"OK: {model_name} → {getattr(response, 'model', '<unknown>')}")
        except Exception as e:
            print(f"FAIL: {model_name} → {e}")
    
    print("\n=== Testing Router with All Supported Models ===")
    for model_name in SUPPORTED_MODELS:
        try:
            print(f"\nTesting router with {model_name}...")
            response = await router.acompletion(
                model=model_name,
                messages=[{"role": "user", "content": "Hello, world!"}],
            )
            print(f"OK: {model_name} → {getattr(response, 'model', '<unknown>')}")
        except Exception as e:
            print(f"FAIL: {model_name} → {e}")

if __name__ == "__main__":
    asyncio.run(test_router())
