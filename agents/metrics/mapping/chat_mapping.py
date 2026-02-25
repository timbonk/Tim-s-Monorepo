"""
Chat index mapping

For rationale on mapping choices (enabled=False, index/doc_values=False, flattened vs nested),
see metrics/mapping/call_mapping.py header comments. The same principles apply here.
"""

CHAT_MAPPING = {
    "mappings": {
        "dynamic": False,
        "properties": {
            "agent_id": {"type": "keyword"},
            "agent_config": {"type": "object", "enabled": False},
            "agent_version": {"type": "float"},
            "agent_template_id": {"type": "keyword"},
            "conversation_id": {"type": "keyword"},
            "created_at": {"type": "date", "format": "epoch_millis"},
            # Our auto updated at pipeline uses {{_ingest.timestamp}} which produces ISO-8601
            "updated_at": {"type": "date", "format": "strict_date_optional_time||epoch_millis"},
            "external_conversation_id": {"type": "keyword"},
            "experiment_id": {"type": "keyword"},
            "finished_at": {"type": "date", "format": "epoch_millis"},
            "duration_seconds": {"type": "long"},
            "ticket_type": {"type": "keyword"},
            "reason": {"type": "keyword"},
            "notes": {"type": "keyword"},
            "status": {"type": "keyword"},
            "from_number": {"type": "keyword"},
            "to_number": {"type": "keyword"},
            # Conversation turns are nested to support per-message queries/aggregations
            "messages": {
                "type": "nested",  # Nested type for a list of messages
                "properties": {
                    # Keep message content minimal to prevent mapping explosion.
                    # If this grows arbitrary, consider object+enabled=False.
                    "content": {
                        "properties": {
                            "text": {
                                "type": "text",
                            },
                            "image_url": {
                                "properties": {
                                    "url": {
                                        "type": "keyword",
                                        "ignore_above": 256,
                                    }
                                }
                            },
                            "type": {
                                "type": "keyword",
                            },
                        }
                    },
                    "role": {"type": "keyword"},
                    "tool_call_id": {"type": "keyword"},  # Tool call ID
                    # IMPORTANT: If writer code ever pushes an ARRAY of tool calls here, map as
                    # "nested" or serialize. This object schema represents a single tool call.
                    "tool_calls": {
                        "properties": {
                            "function": {
                                "properties": {
                                    "arguments": {
                                        "type": "text",
                                        "index": False,
                                    },
                                    "description": {
                                        "type": "text",
                                        "index": False,
                                    },
                                    "name": {
                                        "type": "keyword",
                                    },
                                }
                            },
                            "id": {
                                "type": "keyword",
                            },
                            "type": {
                                "type": "keyword",
                            },
                        }
                    },  # Preserve tool payloads without mapping explosion
                    "timestamp": {
                        "type": "date",
                        "format": "epoch_millis",
                    },  # Timestamp
                    # Store-only: large, varied JSON that we never filter/aggregate on
                    "variable_store": {
                        "type": "flattened",
                        "index": False,
                        "doc_values": False,
                    },  # Store variable store JSON without building an inverted index
                    "sources": {
                        "type": "nested",
                        "properties": {
                            "source": {"type": "keyword"},
                            "title": {"type": "keyword"},
                        },
                    },
                    # Hallucination fields - only set on correction messages
                    # hallucination_detected: true on correction, false/null otherwise
                    "hallucination_detected": {"type": "boolean"},
                    "hallucination_reason": {"type": "text", "index": False},
                    "hallucination_full_text": {"type": "text", "index": False},
                },
            },
            "session_analysis": {
                "type": "object",
                "properties": {
                    "summary": {"type": "text"},
                    "sentiment": {"type": "keyword"},
                    "sentiment_reasoning": {
                        "type": "text",
                        "index": False,
                    },  # Array of strings
                    "resolution_status": {"type": "keyword"},
                    "resolution_reasoning": {
                        "type": "text",
                        "index": False,
                    },  # Array of strings
                    "tags": {"type": "keyword"},  # Array of strings
                    "custom_fields": {
                        "type": "nested",
                        "properties": {
                            "name": {"type": "keyword", "ignore_above": 256},
                            "field_type": {"type": "keyword", "ignore_above": 256},
                            "number_val": {"type": "float"},
                            "boolean_val": {"type": "boolean"},
                            "string_val": {
                                "type": "text",
                                "fields": {
                                    "keyword": {"type": "keyword", "ignore_above": 256}
                                },
                            },
                            "json_val": {"type": "flattened"},
                        },
                    },
                    "message_level_custom_fields": {
                        "type": "nested",
                        "properties": {
                            "field_name": {"type": "keyword", "ignore_above": 256},
                            "results": {
                                "type": "nested",
                                "properties": {
                                    "message_index": {"type": "integer"},
                                    "field_type": {"type": "keyword", "ignore_above": 256},
                                    "number_val": {"type": "float"},
                                    "boolean_val": {"type": "boolean"},
                                    "string_val": {
                                        "type": "text",
                                        "fields": {
                                            "keyword": {"type": "keyword", "ignore_above": 256}
                                        },
                                    },
                                    "json_val": {"type": "flattened"},
                                },
                            },
                        },
                    },
                },
            },
            "api_metrics": {
                "type": "nested",
                "properties": {
                    "name": {"type": "keyword"},
                    "duration_ms": {"type": "long"},
                    "status": {"type": "keyword"},
                    "type": {"type": "keyword"},
                    "args": {"type": "text", "index": False},
                },
            },
            "tool_logs_v2": {
                "type": "nested",
                "properties": {
                    "name": {"type": "keyword"},
                    "duration_ms": {"type": "long"},
                    "timestamp": {"type": "date", "format": "epoch_millis"},
                    "success": {"type": "boolean"},
                    "tool_type": {"type": "keyword"},
                    "output": {"type": "text"},
                    "logs": {
                        "type": "nested",
                        "properties": {
                            "level": {"type": "keyword"},
                            "msg": {"type": "text"},
                        },
                    },
                },
            },
            "hallucination_beta": {
                "type": "object",
                "properties": {
                    "severity": {"type": "keyword"},
                    "reasoning": {"type": "text", "index": False},
                    "result": {"type": "boolean"},
                    "type": {"type": "keyword"},
                },
            },
            "repeat_session": {"type": "boolean"},
            "intent": {"type": "keyword"},
            # Large free-form text; keep searchable only if needed by UX. Otherwise set index=False.
            "human_transcript": {"type": "text"},
        },
    }
}

UPDATED_MAPPING = {
    # Our auto updated at pipeline uses {{_ingest.timestamp}} which produces ISO-8601
    "updated_at": {"type": "date", "format": "strict_date_optional_time||epoch_millis"},
    "human_transcript": {
        "type": "text",
    },
    # Incremental addition: hallucination type classification stored alongside severity
    "hallucination_beta": {
        "type": "object",
        "properties": {
            "type": {
                "type": "keyword"
            },  # values: tool_mismatch | false_information | resolution_fabrication | other
        },
    },
    "from_number": {"type": "keyword"},
    "to_number": {"type": "keyword"},
    "session_analysis": {
        "type": "object",
        "properties": {
            "message_level_custom_fields": {
                "type": "nested",
                "properties": {
                    "field_name": {"type": "keyword", "ignore_above": 256},
                    "results": {
                        "type": "nested",
                        "properties": {
                            "message_index": {"type": "integer"},
                            "field_type": {"type": "keyword", "ignore_above": 256},
                            "number_val": {"type": "float"},
                            "boolean_val": {"type": "boolean"},
                            "string_val": {
                                "type": "text",
                                "fields": {
                                    "keyword": {"type": "keyword", "ignore_above": 256}
                                },
                            },
                            "json_val": {"type": "flattened"},
                        },
                    },
                },
            },
        },
    },
    "api_metrics": {
        "type": "nested",
        "properties": {
            "name": {"type": "keyword"},
            "duration_ms": {"type": "long"},
            "status": {"type": "keyword"},
            "type": {"type": "keyword"},
            "args": {"type": "text", "index": False},
        },
    },
    "tool_logs_v2": {
        "type": "nested",
        "properties": {
            "name": {"type": "keyword"},
            "duration_ms": {"type": "long"},
            "timestamp": {"type": "date", "format": "epoch_millis"},
            "success": {"type": "boolean"},
            "tool_type": {"type": "keyword"},
            "output": {"type": "text"},
            "logs": {
                "type": "nested",
                "properties": {
                    "level": {"type": "keyword"},
                    "msg": {"type": "text"},
                },
            },
        },
    },
}
