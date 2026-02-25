EMAIL_MAPPING = {
    "mappings": {
        "dynamic": False,
        "properties": {
            "agent_id": {"type": "keyword"},
            "agent_config": {"type": "object", "enabled": False},
            "agent_version": {"type": "float"},
            "agent_template_id": {"type": "keyword"},
            "conversation_id": {"type": "keyword"},
            "external_conversation_id": {"type": "keyword"},
            "experiment_id": {"type": "keyword"},
            "created_at": {"type": "date", "format": "epoch_millis"},
            # Our auto updated at pipeline uses {{_ingest.timestamp}} which produces ISO-8601
            "updated_at": {"type": "date", "format": "strict_date_optional_time||epoch_millis"},
            "description": {"type": "text"},
            "finished_at": {"type": "date", "format": "epoch_millis"},
            "duration_seconds": {"type": "long"},
            "ticket_type": {"type": "keyword"},
            "reason": {"type": "keyword"},
            "notes": {"type": "keyword"},
            "status": {"type": "keyword"},
            # Use 'messages' to match chat structure (allows OpenAIMessage.to_elastic_format() reuse)
            "messages": {
                "type": "nested",
                "properties": {
                    "content": {
                        "properties": {
                            "text": {"type": "text"},
                            "image_url": {
                                "properties": {
                                    "url": {"type": "keyword", "ignore_above": 256}
                                }
                            },
                            "type": {"type": "keyword"},
                        },
                    },
                    "role": {"type": "keyword"},
                    "tool_call_id": {"type": "keyword"},
                    "tool_calls": {
                        "properties": {
                            "function": {
                                "properties": {
                                    "arguments": {"type": "text", "index": False},
                                    "description": {"type": "text", "index": False},
                                    "name": {"type": "keyword"},
                                }
                            },
                            "id": {"type": "keyword"},
                            "type": {"type": "keyword"},
                        }
                    },
                    "timestamp": {"type": "date", "format": "epoch_millis"},
                    # Store-only: large, varied JSON that we never filter/aggregate on
                    "variable_store": {
                        "type": "flattened",
                        "index": False,
                        "doc_values": False,
                    },
                    "sources": {
                        "type": "nested",
                        "properties": {
                            "source": {"type": "keyword"},
                            "title": {"type": "keyword"},
                        },
                    },
                    # Email-specific per-message fields
                    "cc": {
                        "type": "nested",
                        "properties": {
                            "email": {"type": "keyword"},
                            "name": {"type": "text"}
                        }
                    },
                    "bcc": {
                        "type": "nested",
                        "properties": {
                            "email": {"type": "keyword"},
                            "name": {"type": "text"}
                        }
                    },
                    "attachments": {
                        "type": "nested",
                        "properties": {
                            "filename": {"type": "keyword"},
                            "content_type": {"type": "keyword"},
                            "size": {"type": "long"},
                            "url": {"type": "keyword"}
                        }
                    },
                }
            },
            "group": {"type": "keyword"},
            # Email-specific top-level fields
            "email_from": {
                "properties": {
                    "email": {"type": "keyword"},
                    "name": {"type": "text"}
                }
            },
            "email_to": {
                "type": "nested",
                "properties": {
                    "email": {"type": "keyword"},
                    "name": {"type": "text"}
                }
            },
            "csat": {"type": "long"},
            "subject": {"type": "keyword"},
            "thread_message_ids": {"type": "keyword"},
            "metadata": {"type": "object", "dynamic": False},
            "tags": {"type": "keyword"},
            "session_analysis": {
                "type": "object",
                "properties": {
                    "summary": {"type": "text"},
                    "sentiment": {"type": "keyword"},
                    "sentiment_reasoning": {
                        "type": "text",
                        "index": False,
                    },
                    "resolution_status": {"type": "keyword"},
                    "resolution_reasoning": {
                        "type": "text",
                        "index": False,
                    },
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
                                        "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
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
            "repeat_session": {"type": "boolean"},
            "intent": {"type": "keyword"},
        }
    }
}

# Incremental additions applied to existing indices via the mapping update script.
UPDATED_MAPPING = {
    "agent_template_id": {"type": "keyword"},
    "external_conversation_id": {"type": "keyword"},
    "experiment_id": {"type": "keyword"},
    "thread_message_ids": {"type": "keyword"},
    "messages": {
        "type": "nested",
        "properties": {
            "tool_calls": {
                "properties": {
                    "function": {
                        "properties": {
                            "arguments": {"type": "text", "index": False},
                            "description": {"type": "text", "index": False},
                            "name": {"type": "keyword"},
                        }
                    },
                    "id": {"type": "keyword"},
                    "type": {"type": "keyword"},
                }
            },
            "variable_store": {
                "type": "flattened",
                "index": False,
                "doc_values": False,
            },
            "sources": {
                "type": "nested",
                "properties": {
                    "source": {"type": "keyword"},
                    "title": {"type": "keyword"},
                },
            },
            "cc": {
                "type": "nested",
                "properties": {
                    "email": {"type": "keyword"},
                    "name": {"type": "text"}
                }
            },
            "bcc": {
                "type": "nested",
                "properties": {
                    "email": {"type": "keyword"},
                    "name": {"type": "text"}
                }
            },
            "attachments": {
                "type": "nested",
                "properties": {
                    "filename": {"type": "keyword"},
                    "content_type": {"type": "keyword"},
                    "size": {"type": "long"},
                    "url": {"type": "keyword"}
                }
            },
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
            },
            "resolution_status": {"type": "keyword"},
            "resolution_reasoning": {
                "type": "text",
                "index": False,
            },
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
    "repeat_session": {"type": "boolean"},
    "intent": {"type": "keyword"},
}
