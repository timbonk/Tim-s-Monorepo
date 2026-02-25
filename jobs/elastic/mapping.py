from datetime import datetime
from typing import Any, Dict, List

"""
Elastic Mapping

Converts data objects to Elasticsearch documents using a mapping schema.
Handles field type conversion, manual field mapping, and metadata collection.

Features:
- Supports nested objects, arrays, dates, keywords, text
- Allows manual field remapping (e.g. 'type' (Zendesk key) -> 'ticket_type' (Elastic key))
- Collects specified fields into metadata
"""

class ElasticMapping:
    def __init__(
        self,
        mapping: Dict[str, Any]
    ):
        self.mapping = mapping

    @classmethod
    def build_structure(cls, data_source: Any, mapping_props: Dict, target_dict: Dict, 
                       manual_mappings: Dict[str, str] = None, metadata_fields: List[str] = None) -> None:
        """
        Build an Elasticsearch document structure based on mapping properties
        
        Args:
            data_source: Source data object
            mapping_props: Elasticsearch mapping properties
            target_dict: Target dictionary to build
            manual_mappings: Dict of elastic_field -> source_field mappings
            metadata_fields: List of fields to include in metadata
        """
        try:
            # Initialize metadata if not exists
            # metadata includes extra key/values that be indexed in elastic
            if 'metadata' not in target_dict:
                target_dict['metadata'] = {}

            # Handle manual mappings FIRST
            # This allows us to save specific Zendesk keys to known Elastic keys
            if manual_mappings:
                for elastic_field, source_field in manual_mappings.items():
                    if hasattr(data_source, source_field):
                        value = getattr(data_source, source_field)
                        target_dict[elastic_field] = value

            # Get metadata fields provided and store info
            if metadata_fields:
                source_attrs = {attr: getattr(data_source, attr) 
                             for attr in metadata_fields 
                             if hasattr(data_source, attr)}
            else:
                source_attrs = {}

            # Handle the rest of the mapping, any matched names will be added to existing Elastic key
            for field_name, field_spec in mapping_props.items():
                try:
                    # Skip fields that were manually mapped
                    if manual_mappings and field_name in target_dict:
                        continue
                        
                    field_type = field_spec.get('type')
                    
                    # Handle field based on its type from mapping
                    if field_type == 'object':
                        target_dict[field_name] = {}
                        if 'properties' in field_spec:
                            cls.build_structure(data_source, field_spec['properties'], target_dict[field_name])
                    
                    elif field_type == 'nested':
                        target_dict[field_name] = []
                        if 'properties' in field_spec:
                            nested_item = {}
                            cls.build_structure(data_source, field_spec['properties'], nested_item)
                            target_dict[field_name].append(nested_item)
                    
                    elif field_type == 'date':
                        if hasattr(data_source, field_name):
                            date_value = getattr(data_source, field_name)
                            if isinstance(date_value, datetime):
                                target_dict[field_name] = int(date_value.timestamp() * 1000)
                                source_attrs.pop(field_name, None)
                        else:
                            target_dict[field_name] = None
                    
                    elif field_type in ['keyword', 'text', 'long', 'float']:
                        if hasattr(data_source, field_name):
                            target_dict[field_name] = getattr(data_source, field_name)
                            source_attrs.pop(field_name, None)
                        else:
                            target_dict[field_name] = None

                except Exception as e:
                    print(f"Error processing field {field_name}: {e}")
                    target_dict[field_name] = None

            # Add metadata fields
            target_dict['metadata'].update(source_attrs)

        except Exception as e:
            print(f"Error in build_structure: {e}")
            target_dict['metadata'] = target_dict.get('metadata', {})
