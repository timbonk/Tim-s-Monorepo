import os

_ACTIONS_SERVER_PORT = os.environ.get('ACTIONS_SERVER_PORT', '8989')
_ACTIONS_BASE_URL = f"http://127.0.0.1:{_ACTIONS_SERVER_PORT}"

CONFIG_CLAUDE_3_7_SONNET_TRANSFER_TO_AGENT = {
    "id": "agent_1",
    "initial_speaker": "AI_FIRST",
    "voice_config": {
        "id": 1,
        "language": "en-US",
        "min_silence_duration": 0.4,
        "min_speech_duration_seconds": 0.3,
        "sensitivity_threshold": 0.7,
        "should_transfer_using_sip_refer": True,
        "allow_keypad_input_tool": False,
        "allow_send_sms_tool": False,
        "dtmf_config": {"enabled": False, "delay_after_press_ms": 1000},
        "agent": "agent_1",
        "background_sound_config": {
            "enabled": False,
            "sound": "none",
            "volume": 0.5,
            "url": None
        },
        "transcription_config": {
            "service": "deepgram",
            "prompt": None
        }
    },
    "agent_template": {
        "id": "agent_template_1",
        "latest_version": "agent_1",
        "agent_type": "VOICE",
        "created_at": "2025-02-18T03:37:48.156895Z",
        "description": "",
        "name": "Simple voice agent",
        "org_id": "org_1",
        "recording_config": {"record_audio": False, "save_chat_history": False},
        "updated_at": "2025-02-18T03:37:48.166005Z",
        "user_id": "user_1",
    },
    "actions": [
        {
            "id": "action_1",
            "name": "get_product_info",
            "description": "Get the product information and details by product id",
            "org_id": "org_1",
            "user_id": "user_1",
            "method": "POST",
            "url": f"{_ACTIONS_BASE_URL}/product_info",
            "headers": [],
            "input_schema": {
                "type": "object",
                "title": "GetProductInfoRequest",
                "required": ["product_id"],
                "properties": {
                    "product_id": {
                        "type": "string",
                        "description": "The id of the product to get the product information and details of",
                    }
                },
                "description": "Get the product information and details by product id",
            },
            "status": "LIVE",
            "code_to_extract": None,
            "tested": True,
            "tested_fields": [],
            "created_at": "2025-02-28T00:38:16.677863Z",
            "updated_at": "2025-02-28T00:40:12.373021Z",
            "is_available_to_llm": True,
        },
        {
            "id": "action_2",
            "name": "get_all_product_info",
            "description": "Get information about all products",
            "org_id": "org_1",
            "user_id": "user_1",
            "method": "POST",
            "url": f"{_ACTIONS_BASE_URL}/all_product_info",
            "headers": [],
            "input_schema": {
                "type": "object",
                "title": "GetAllProductInfoRequest",
                "required": [],
                "properties": {},
                "description": "Get information about all products",
            },
            "status": "LIVE",
            "code_to_extract": None,
            "tested": True,
            "tested_fields": [],
            "created_at": "2025-02-28T00:41:04.979296Z",
            "updated_at": "2025-02-28T00:41:18.300324Z",
            "is_available_to_llm": True,
        },
        {
            "id": "action_3",
            "name": "get_order_status",
            "description": "Get the order status of a product by product id",
            "org_id": "org_1",
            "user_id": "user_1",
            "method": "POST",
            "url": f"{_ACTIONS_BASE_URL}/order_status",
            "headers": [],
            "input_schema": {
                "type": "object",
                "title": "GetOrderStatusRequest",
                "required": ["product_id"],
                "properties": {
                    "product_id": {
                        "type": "string",
                        "description": "The id of the product to get the order status of",
                    }
                },
                "description": "Get the order status of a product by product id",
            },
            "status": "LIVE",
            "code_to_extract": None,
            "tested": True,
            "tested_fields": [],
            "created_at": "2025-02-28T00:35:58.248841Z",
            "updated_at": "2025-02-28T00:36:45.515003Z",
            "is_available_to_llm": True,
        },
    ],
    "created_at": 1739849868158,
    "updated_at": 1741234208111,
    "agent_type": "VOICE",
    "name": "Simple voice agent",
    "description": "",
    "org_id": "org_1",
    "recording_config": {"record_audio": False, "save_chat_history": False},
    "repeat_session_config": {},
    "reasoning_actions": [],
    "version": "1.0",
    "llm_model": "claude-3-7-sonnet",
    "system_prompt": "You are a helpful assistant. You can fetch information about all products or single product by id. You can also fetch order statuses by id.\n\nUse the following values to answer user queries. If the value is not present, fetch using your tools and ask the user question for clarification on the product id and name. Don't ask the id directly, but ask them the name and given the products, figure out the id. If not able to figure out product id, use the whole product catalog to figure out the id based on the name. Don't guess the id, always use products to find it out. DON'T say the product id, always use the product name. NEVER guess the product id.\n\n- Products: {products}\n\n- Product id: {product_id}\n\n- Product name: {product_name}",
    "human_transfer_config": {
        "enabled": False,
        "instructions": "When the user asks to be transferred",
        "transfer_reasons": [],
    },
    "close_ticket_config": {
        "enabled": True,
        "instructions": "End conversation whenever the user just says thank you and has nothing else to say.",
        "close_reasons": [],
    },
    "output_schema": None,
    "llm_reasoning_schema": None,
    "initialization_code": "",
    "preprocessing_code": "",
    "postprocessing_code": "",
    "rag_config": {"kb_configs": [], "final_doc_count": 0},
    "variable_store_schema": {
        "type": "object",
        "$defs": {
            "Product": {
                "type": "object",
                "title": "Product",
                "required": ["id", "name", "price"],
                "properties": {
                    "id": {"type": "string", "title": "Id"},
                    "name": {"type": "string", "title": "Name"},
                    "price": {"type": "string", "title": "Price"},
                },
            }
        },
        "title": "VariableStore",
        "properties": {
            "products": {
                "anyOf": [
                    {
                        "type": "object",
                        "additionalProperties": {"$ref": "#/$defs/Product"},
                    },
                    {"type": "null"},
                ],
                "title": "Products",
                "default": None,
            },
            "product_id": {
                "anyOf": [{"type": "string"}, {"type": "null"}],
                "title": "Product Id",
                "default": None,
            },
            "product_name": {
                "anyOf": [{"type": "string"}, {"type": "null"}],
                "title": "Product Name",
                "default": None,
            },
        },
    },
    "initialization_schema": None,
    "identity_config": {
        "strategy": "random",
        "identities": [
            {
                "agent_name": "order status agent",
                "voice_settings": {
                    "voice_id": "FVQMzxJGPUBtfz1Azdoy",
                    "voice_speed": 1,
                    "voice_provider": "elevenlabs",
                },
            }
        ],
        "probabilities": {"0": 1},
    },
    "min_delay_after_user": 0,
    "min_delay_after_agent": 0,
    "inactivity_config": {
        "steps": [
            {"timeout": 10, "sample_messages": ["Can I help you with something else?"]}
        ],
        "enabled": False,
        "close_at_end": False,
    },
    "welcome_messages": [
        {"text": "Hi, how can I help you today?", "use_variation": False}
    ],
    "executable_code_blocks": [],
    "guardrails": [],
    "metadata": {},
    "is_public": True,
    "transferable_to_agents": [
        {
            "id": "agent_ttr_1",
            "created_at": 1740551338629,
            "updated_at": 1740551338629,
            "transfer_instructions": "Transfer if a user needs a refund or wants to know about their refund status for a particular product. If we don't know the id yet try to find that out first using products and the product name. Ask the product name from the user if necessary",
            "from_agent": "agent_1",
            "to_agent": "agent_2",
        }
    ],
    "all_possible_transferable_agents": [
        {
            "id": "agent_2",
            "initial_speaker": "AI_FIRST",
            "voice_config": {
                "id": 2,
                "language": "en-US",
                "min_silence_duration": 0.5,
                "min_speech_duration_seconds": 0.5,
                "sensitivity_threshold": 0.7,
                "should_transfer_using_sip_refer": False,
                "allow_keypad_input_tool": False,
                "allow_send_sms_tool": False,
                "dtmf_config": {
                    "enabled": False,
                    "delay_after_press_ms": 1000
                },
                "agent": "agent_2",
                "background_sound_config": {
                    "enabled": False,
                    "sound": "none",
                    "volume": 0.5,
                    "url": None
                },
                "transcription_config": {
                    "service": "deepgram",
                    "prompt": None
                }
            },
            "agent_template": {
                "id": "agent_template_2",
                "latest_version": "agent_2",
                "agent_type": "VOICE",
                "created_at": "2025-02-25T07:06:51.790850Z",
                "description": "",
                "name": "Voice test 2",
                "org_id": "org_1",
                "recording_config": {
                    "record_audio": False,
                    "save_chat_history": False
                },
                "updated_at": "2025-02-25T07:06:51.804052Z",
                "user_id": "user_1"
            },
            "actions": [
                {
                    "id": "action_4",
                    "name": "process_refund",
                    "description": "Process the refund for a product by product id",
                    "org_id": "org_1",
                    "user_id": "user_1",
                    "method": "POST",
                    "url": f"{_ACTIONS_BASE_URL}/refund",
                    "headers": [],
                    "input_schema": {
                        "type": "object",
                        "title": "ProcessRefundRequest",
                        "required": [
                            "product_id"
                        ],
                        "properties": {
                            "product_id": {
                                "type": "string",
                                "description": "The id of the product to process the refund for"
                            }
                        },
                        "description": "Process the refund for a product by product id"
                    },
                    "status": "LIVE",
                    "code_to_extract": None,
                    "tested": True,
                    "tested_fields": [],
                    "created_at": "2025-02-28T00:43:21.379812Z",
                    "updated_at": "2025-02-28T00:44:21.985359Z",
                    "is_available_to_llm": True
                },
                {
                    "id": "action_5",
                    "name": "get_refund_status",
                    "description": "Get the refund status of a product by product id",
                    "org_id": "org_1",
                    "user_id": "user_1",
                    "method": "POST",
                    "url": f"{_ACTIONS_BASE_URL}/refund_status",
                    "headers": [],
                    "input_schema": {
                        "type": "object",
                        "title": "GetRefundStatusRequest",
                        "required": [
                            "product_id"
                        ],
                        "properties": {
                            "product_id": {
                                "type": "string",
                                "description": "The id of the product to get the refund status of"
                            }
                        },
                        "description": "Get the refund status of a product by product id"
                    },
                    "status": "LIVE",
                    "code_to_extract": None,
                    "tested": True,
                    "tested_fields": [],
                    "created_at": "2025-02-28T00:42:22.855783Z",
                    "updated_at": "2025-02-28T00:42:38.144998Z",
                    "is_available_to_llm": True
                }
            ],
            "created_at": 1740467211794,
            "updated_at": 1741148388449,
            "agent_type": "VOICE",
            "name": "Voice test 2",
            "description": "",
            "org_id": "org_1",
            "recording_config": {
                "record_audio": False,
                "save_chat_history": False
            },
            "repeat_session_config": {},
            "reasoning_actions": [],
            "version": "1.0",
            "llm_model": "claude-3-7-sonnet",
            "system_prompt": "You are a helpful assistant. You can fetch information about refund statuses by product id and process a refund on behalf of the user for a product id.\n\nUse the following values to answer user queries. If the value is not present, fetch using your tools and ask the user question for clarification on the product id and name. Don't ask the id directly, but ask them the name and given the products, figure out the id. If we don't know the products, use a tool or a specialized agent to figure that out. NEVER guess the product id.\n\n- Product id: {product_id}\n\n- Product name: {product_name}",
            "human_transfer_config": {
                "enabled": False,
                "instructions": "When the user asks to be transferred",
                "transfer_reasons": []
            },
            "close_ticket_config": {
                "enabled": True,
                "instructions": "End conversation whenever the user just says thank you and has nothing else to say.",
                "close_reasons": []
            },
            "output_schema": None,
            "llm_reasoning_schema": None,
            "initialization_code": "",
            "preprocessing_code": "",
            "postprocessing_code": "",
            "rag_config": {
                "kb_configs": [],
                "final_doc_count": 0
            },
            "variable_store_schema": {
                "type": "object",
                "title": "VariableStore",
                "properties": {
                    "product_id": {
                        "anyOf": [
                            {
                                "type": "string"
                            },
                            {
                                "type": "null"
                            }
                        ],
                        "title": "Product Id",
                        "default": None
                    },
                    "product_name": {
                        "anyOf": [
                            {
                                "type": "string"
                            },
                            {
                                "type": "null"
                            }
                        ],
                        "title": "Product Name",
                        "default": None
                    }
                }
            },
            "initialization_schema": None,
            "identity_config": {
                "strategy": "random",
                "identities": [
                    {
                        "agent_name": "",
                        "voice_settings": {
                            "voice_id": "xlZUmEAVvodwMwBwnSV6",
                            "voice_speed": 1,
                            "voice_provider": "elevenlabs"
                        }
                    }
                ],
                "probabilities": {
                    "0": 1
                }
            },
            "min_delay_after_user": 0,
            "min_delay_after_agent": 0,
            "inactivity_config": {
                "steps": [],
                "enabled": False,
                "close_at_end": False
            },
            "welcome_messages": [
                {
                    "text": "Hi, how are you?",
                    "use_variation": False
                }
            ],
            "executable_code_blocks": [],
            "guardrails": [],
            "metadata": {},
            "is_public": True,
            "transferable_to_agents": [
                {
                    "id": "agent_ttr_2",
                    "created_at": 1740551734177,
                    "updated_at": 1740551734177,
                    "transfer_instructions": "Transfer when user wants to know what all product and product ids are there, to get product information about a single product by product id, what's the status an order. To get to know what product id user is talking about, fetch products using this and ask the user for the product name. To fetch product id, we first have to fetch all products and figure out product id from there. Never guess the product id",
                    "from_agent": "agent_2",
                    "to_agent": "agent_1"
                }
            ],
        }
    ]
}

AGENT_CONFIG_MAP = {
    "claude_3_7_sonnet_transfer_to_agent": CONFIG_CLAUDE_3_7_SONNET_TRANSFER_TO_AGENT,
}
