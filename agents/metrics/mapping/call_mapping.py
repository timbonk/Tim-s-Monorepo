"""
Call index mapping

Guidance on store-only vs searchable fields
- object with enabled=False: store raw JSON in _source without indexing subfields. Use for
  large/high-cardinality blobs we never filter or aggregate (e.g., agent_config). This avoids
  mapping explosion and reduces heap.
- index=False + doc_values=False: keep only in _source (no inverted index or columnar storage).
  Use when values are read back for display or debugging (e.g., messages[*].variable_store).
- flattened: lightweight key/value container for a single JSON object that supports term queries
  on keys without deep mappings. IMPORTANT: flattened expects a single object, not an array.
  If you need arrays of objects, use type "nested" or serialize prior to indexing.
"""

CALL_MAPPING = {
    "mappings": {
        "dynamic": False,
        "properties": {
            "call_id": {"type": "keyword"},
            "environment": {"type": "keyword"},
            "external_conversation_id": {"type": "keyword"},
            "billing_sku": {"type": "keyword"},
            "created_at": {"type": "date", "format": "epoch_millis"},
            # Our auto updated at pipeline uses {{_ingest.timestamp}} which produces ISO-8601
            "updated_at": {"type": "date", "format": "strict_date_optional_time||epoch_millis"},
            "finished_at": {"type": "date", "format": "epoch_millis"},
            "from_number": {"type": "keyword"},
            "to_number": {"type": "keyword"},
            "call_medium": {"type": "keyword"},
            "duration_seconds": {"type": "integer"},
            "recording_url": {"type": "keyword"},
            "status": {"type": "keyword"},
            "reason": {"type": "keyword"},
            "is_outbound": {"type": "boolean"},
            "parent_call_id": {"type": "keyword"},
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
                            "image_url": {"properties": {"url": {"type": "keyword"}}},
                            "type": {
                                "type": "keyword",
                            },
                        }
                    },
                    "duration_ms": {"type": "float"},
                    "role": {"type": "keyword"},
                    "tool_call_id": {"type": "keyword"},  # Tool call ID
                    # WARNING: This structure represents a single tool call object schema.
                    # OpenAIMessage.tool_calls is a list[ToolCall]. If writer code attempts to
                    # index an array here, you MUST map this field as "nested" (queryable) or as
                    # an object with enabled=False (store-only), or serialize the list to a string.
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
                    },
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
                            "id": {"type": "keyword"},
                            "source": {"type": "keyword"},
                            "title": {"type": "keyword"},
                        },
                    },
                    # Per-turn latency fields (only populated for assistant messages)
                    "speech_id": {"type": "keyword"},
                    "eou_delay_ms": {"type": "float"},
                    "llm_ttft_ms": {"type": "float"},
                    "tts_ttfb_ms": {"type": "float"},
                    "e2e_latency_ms": {"type": "float"},
                    # Hallucination detection (voice): only set on correction messages
                    # hallucination_detected: true | false
                    "hallucination_detected": {"type": "boolean"},
                    "hallucination_reason": {"type": "text", "index": False},
                    "hallucination_full_text": {"type": "text", "index": False},
                },
            },
            "agent_template_id": {"type": "keyword"},
            "agent_id": {"type": "keyword"},
            "agent_name": {"type": "keyword"},
            "agent_version": {"type": "float"},
            # Large config blob; stored under _source only to avoid index costs
            "agent_config": {"type": "object", "enabled": False},
            "initialization_values": {
                # Use flattened for exact term queries on keys like preferred_language
                # (no wildcards on flattened; use terms only)
                "type": "flattened",
            },
            "call_quality_metrics": {
                "properties": {
                    "llm": {
                        "properties": {
                            "avg_ttft": {"type": "float"},
                            "p95_ttft": {"type": "float"},
                        }
                    },
                    "tts": {
                        "properties": {
                            "avg_ttfb": {"type": "float"},
                            "p95_ttfb": {"type": "float"},
                        }
                    },
                    "e2e": {
                        "properties": {
                            "avg_e2e": {"type": "float"},
                            "p95_e2e": {"type": "float"},
                        }
                    },
                    "startup": {
                        "properties": {
                            "time_to_first_ai_turn_ms": {"type": "long"},
                            "time_to_answer_ms": {"type": "long"},
                        }
                    },
                }
            },
            "sentiment_score": {"type": "float"},
            "intent": {"type": "keyword"},
            "geo_location": {"type": "geo_point"},
            "transfer_to": {"type": "keyword"},
            "incorrect_interrupts": {"type": "integer"},
            "error_details": {
                "type": "text",
                "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
            },
            "experiment_id": {"type": "keyword"},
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
                    "transfer_summary": {"type": "text", "index": False},
                    "tags": {"type": "keyword"},
                    "custom_fields": {
                        "type": "nested",
                        "properties": {
                            "name": {"type": "keyword", "ignore_above": 256},
                            "field_type": {"type": "keyword", "ignore_above": 256},
                            "number_val": {"type": "float"},
                            "boolean_val": {"type": "boolean"},
                            "string_val": {
                                "type": "text",
                                "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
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
            "hallucination_beta": {
                "type": "object",
                "properties": {
                    "severity": {"type": "keyword"},
                    "reasoning": {"type": "text", "index": False},
                    "result": {"type": "boolean"},
                    "type": {"type": "keyword"},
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
            "repeat_session": {"type": "boolean"},
            "tool_logs_v2": {
                "type": "nested",
                "properties": {
                    "name": {"type": "keyword"},
                    "duration_ms": {"type": "long"},
                    "timestamp": {"type": "date", "format": "epoch_millis"},
                    "success": {"type": "boolean"},
                    "tool_type": {"type": "keyword"},
                    # Consider index=False if not queried to reduce inverted index size
                    "output": {"type": "text"},
                    "logs": {
                        "type": "nested",
                        "properties": {
                            "level": {"type": "keyword"},
                            # Consider index=False if only displayed in UI
                            "msg": {"type": "text"},
                        },
                    },
                },
            },
            "language": {"type": "keyword"},
            "dwr": {
                "type": "object",
                "properties": {
                    "result": {"type": "keyword"},
                    "csat_score": {"type": "integer"},
                    "feedback": {"type": "text"},
                    "capture_method": {"type": "keyword"},
                    "question_asked": {"type": "boolean"},
                    "sms": {
                        "type": "object",
                        "properties": {
                            "phone_number": {"type": "keyword"},
                            "sent_at": {"type": "date", "format": "epoch_millis"},
                            "received_at": {"type": "date", "format": "epoch_millis"},
                            "sent_sid": {"type": "keyword"},
                            "received_sid": {"type": "keyword"},
                        },
                    },
                },
            },
            "linked_call_ids": {
                "type": "keyword",
            },
            # Large free-form text; keep searchable only if needed by UX. Otherwise set index=False.
            "human_transcript": {"type": "text"},
        },
    }
}

# This dictionary ensures that moving forward, all new orgs will have the new mapping attributes for all new attributes.
# It will not remove or replace existing attributes.
ENFORCED_MAPPING = {
    # Our auto updated at pipeline uses {{_ingest.timestamp}} which produces ISO-8601
    "updated_at": {"type": "date", "format": "strict_date_optional_time||epoch_millis"},
    "human_transcript": {
        "type": "text",
    },
    "hallucination_beta": {
        "type": "object",
        "properties": {
            "type": {
                "type": "keyword"
            },  # tool_mismatch | false_information | resolution_fabrication | other
        },
    },
    "dwr": {
        "type": "object",
        "properties": {
            "csat_score": {"type": "integer"},
        },
    },
    "parent_call_id": {"type": "keyword"},
    "billing_sku": {"type": "keyword"},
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
                                "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
                            },
                            "json_val": {"type": "flattened"},
                        },
                    },
                },
            },
        },
    },
}
