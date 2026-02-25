import json
import os

from logger import GlobalLogger


class CustomMappingManager:
    """
    Manages custom mappings for different organizations.
    Provides a centralized way to load and apply organization-specific mappings.
    """
    
    # Dictionary of known organization IDs and their names
    ORG_MAPPINGS = {
        'da0364c3-44e9-4421-947f-e314f5246e12': 'postman', # GigaML local orgID for testing
        'c76962a7-0ccb-4921-921d-47308d379166': 'postman' 
    }
    
    # Cache for loaded mappings
    _mapping_cache = {}
    
    @classmethod
    def get_org_name(cls, org_id):
        """Get the organization name from its ID"""
        return cls.ORG_MAPPINGS.get(org_id)
    
    @classmethod
    def has_custom_mapping(cls, org_id, mapping_type=None):
        """
        Check if an organization has custom mappings
        
        Args:
            org_id: The organization ID
            mapping_type: Optional specific mapping type to check
            
        Returns:
            bool: True if custom mappings exist, False otherwise
        """
        # Check cache first
        cache_key = f"{org_id}:{mapping_type}" if mapping_type else org_id
        if cache_key in cls._mapping_cache:
            return True
            
        org_name = cls.get_org_name(org_id)
        if not org_name:
            return False
                    
        if mapping_type:
            # Check for specific mapping type
            mapping_path = os.path.join(
                os.path.dirname(__file__),
                org_name,
                f"{mapping_type}_mapping.json"
            )
            return os.path.exists(mapping_path)
        else:
            # Check if org directory exists
            org_dir = os.path.join(os.path.dirname(__file__), org_name)
            return os.path.isdir(org_dir)
    
    @classmethod
    def get_available_mappings(cls, org_id):
        """
        Get a list of available mapping types for an organization
        
        Args:
            org_id: The organization ID
            
        Returns:
            list: List of available mapping types
        """
        org_name = cls.get_org_name(org_id)
        if not org_name:
            return []
            
        org_dir = os.path.join(os.path.dirname(__file__), org_name)
        if not os.path.isdir(org_dir):
            return []
            
        # Look for *_mapping.json files
        mapping_types = []
        for filename in os.listdir(org_dir):
            if filename.endswith('_mapping.json'):
                mapping_type = filename.replace('_mapping.json', '')
                mapping_types.append(mapping_type)
                
        return mapping_types
    
    @classmethod
    def load_mapping(cls, org_id, mapping_type):
        """
        Load a specific mapping for an organization
        
        Args:
            org_id: The organization ID
            mapping_type: The type of mapping to load (e.g., 'group')
            
        Returns:
            dict: The mapping as a dictionary for fast lookups, or None if not found
        """
        # Check cache first
        cache_key = f"{org_id}:{mapping_type}"
        if cache_key in cls._mapping_cache:
            return cls._mapping_cache[cache_key]
            
        org_name = cls.get_org_name(org_id)
        if not org_name:
            return None
            
        try:
            mapping_path = os.path.join(
                os.path.dirname(__file__),
                org_name,
                f"{mapping_type}_mapping.json"
            )
            
            if not os.path.exists(mapping_path):
                return None
                
            with open(mapping_path, 'r') as f:
                mapping_data = json.load(f)
                
            # For group mapping, convert to ID -> name format
            if mapping_type == 'group':
                # Convert group_id to both string and integer keys for flexibility
                mapping_dict = {}
                for item in mapping_data:
                    group_id = item['group_id']
                    group_name = item['group_name']
                    # Store with both string and integer keys
                    mapping_dict[str(group_id)] = group_name
                    mapping_dict[group_id] = group_name                
            else:
                # For other mappings, use as-is
                mapping_dict = mapping_data
                
            # Store in cache
            cls._mapping_cache[cache_key] = mapping_dict
                
            GlobalLogger.info(f"Loaded {org_name} {mapping_type} mapping with {len(mapping_dict)} items")
            return mapping_dict
            
        except Exception as e:
            GlobalLogger.error(f"Failed to load {mapping_type} mapping for {org_name}: {e}")
            return None
    
    @classmethod
    def apply_mapping(cls, org_id, document, metadata_field, target_field):
        """
        Apply a mapping to a document field based on metadata
        
        Args:
            org_id: The organization ID
            document: The document to modify
            metadata_field: The field in metadata to use as source
            target_field: The field to set in the document
            
        Returns:
            bool: True if mapping was applied, False otherwise
        """
        # Debug the document structure
        GlobalLogger.info(f"Document keys: {list(document.keys())}")
        if 'metadata' in document:
            GlobalLogger.info(f"Metadata keys: {list(document['metadata'].keys())}")
        
        # Skip if no metadata or field doesn't exist
        if 'metadata' not in document or metadata_field not in document['metadata']:
            GlobalLogger.info(f"Missing metadata or {metadata_field} in metadata")
            document[target_field] = "Unknown"
            return False
        
        source_value = document['metadata'][metadata_field]
        
        if source_value is None:
            document[target_field] = "Unknown"
            return False
        
        # Load mapping (assuming mapping_type is same as target_field)
        mapping = cls.load_mapping(org_id, target_field)
        if not mapping:
            GlobalLogger.info(f"No mapping found for {target_field}")
            document[target_field] = "Unknown"
            return False
        
        GlobalLogger.info(f"Mapping keys: {list(mapping.keys())}")
        
        # Try multiple formats for matching
        source_value_str = str(source_value)
        source_value_int = int(source_value) if isinstance(source_value, (int, float, str)) and str(source_value).isdigit() else None
        
        # Check if any of the keys in the mapping match our source value
        for key in mapping.keys():
            if str(key) == source_value_str or key == source_value or (source_value_int is not None and key == source_value_int):
                document[target_field] = mapping[key]
                return True
        
        # If we get here, no match was found
        document[target_field] = "Unknown"
        return False
