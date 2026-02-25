from typing import Optional
from services.types import TicketMedium, TicketFilter
from logger import Backend
from clients.elastic import elastic_client
from services.tickets_service import tickets_service


class JourneyService:
    def __init__(self):
        pass

    def process_dynamic_node_chart(self, org_id: str, filter_params: TicketFilter, index: str, journey_steps: list) -> Optional[dict]:
        """Process a dynamic node chart based on the provided journey steps."""
        try:
            # Check if sub_intents is in the journey steps (handle both singular and plural)
            has_sub_intents = "sub_intents" in journey_steps
            
            # Build the aggregation query dynamically based on journey steps
            aggregations = {}
            current_agg = aggregations
                        
            # Create nested aggregations for each step
            for i, step in enumerate(journey_steps):                
                if step in ["sub_intents"]:
                    # For sub_intents, create separate aggregations for each position
                    agg_name = f"step_{i}_{step}"
                    current_agg[agg_name] = {
                        "scripted_metric": {
                            "init_script": "state.positions = new HashMap(); state.flows = new HashMap();",
                            "map_script": """
                                if (params._source.containsKey('sub_intents') && params._source.sub_intents != null) {
                                    def sub_intents = params._source.sub_intents;
                                    for (int pos = 0; pos < sub_intents.size(); pos++) {
                                        def value = sub_intents[pos];
                                        if (value != null) {
                                            def pos_key = pos + '_' + value;
                                            if (!state.positions.containsKey(pos_key)) {
                                                state.positions[pos_key] = 0;
                                            }
                                            state.positions[pos_key]++;
                                            
                                            // Track the actual flow between positions
                                            if (pos > 0) {
                                                def prev_value = sub_intents[pos-1];
                                                if (prev_value != null) {
                                                    def flow_key = (pos-1) + '_' + prev_value + '->' + pos + '_' + value;
                                                    if (!state.flows.containsKey(flow_key)) {
                                                        state.flows[flow_key] = 0;
                                                    }
                                                    state.flows[flow_key]++;
                                                }
                                            }
                                        }
                                    }
                                }
                            """,
                            "combine_script": "return [state.positions, state.flows];",
                            "reduce_script": """
                                def result_positions = new HashMap();
                                def result_flows = new HashMap();
                                
                                for (state_data in states) {
                                    def positions = state_data[0];
                                    def flows = state_data[1];
                                    
                                    // Combine positions
                                    for (entry in positions.entrySet()) {
                                        def key = entry.getKey();
                                        def count = entry.getValue();
                                        if (!result_positions.containsKey(key)) {
                                            result_positions[key] = 0;
                                        }
                                        result_positions[key] += count;
                                    }
                                    
                                    // Combine flows
                                    for (entry in flows.entrySet()) {
                                        def key = entry.getKey();
                                        def count = entry.getValue();
                                        if (!result_flows.containsKey(key)) {
                                            result_flows[key] = 0;
                                        }
                                        result_flows[key] += count;
                                    }
                                }
                                
                                return [result_positions, result_flows];
                            """
                        }
                    }
                else:
                    field_name = self.get_field_name_for_step(step, org_id, filter_params.ticket_medium)
                    agg_name = f"step_{i}_{step}"
                    
                    current_agg[agg_name] = {
                        "terms": {
                            "field": field_name,
                            "size": 1000
                        }
                    }
                
                # Add nested aggregation for next step if not the last step
                if i < len(journey_steps) - 1:
                    current_agg[agg_name]["aggs"] = {}
                    current_agg = current_agg[agg_name]["aggs"]
            
            # Build the base query using the tickets service
            base_query = tickets_service._build_query(filter_params, org_id)
            
            # Remove pagination and sorting from the base query for aggregations
            if "from" in base_query:
                del base_query["from"]
            if "size" in base_query:
                del base_query["size"]
            if "sort" in base_query:
                del base_query["sort"]
            
            # Add aggregations to the query
            base_query["aggs"] = aggregations
            Backend.info(f"Final aggregations structure: {aggregations}")
            
            # First, let's check if there's any data in the index at all
            simple_query = {
                "query": base_query["query"],
                "size": 0
            }
            
            response = elastic_client.client.search(index=index, body=base_query)
            Backend.info(f"Elasticsearch response aggregations keys: {list(response.get('aggregations', {}).keys())}")
                        
            if not response or 'aggregations' not in response:
                return None
                        
            # Build node chart data from the aggregations
            node_chart_data = self.build_dynamic_node_chart_data(response['aggregations'], journey_steps, has_sub_intents)
            
            # Check if we have any data
            if not node_chart_data['nodes'] or not node_chart_data['links']:
                return None
            
            # Create the chart response
            chart_response = {
                "id": "journey_node_chart",
                "title": "Customer Journey Flow",
                "type": "sankey",
                "data": {
                    "chart_data": node_chart_data
                }
            }
            
            return chart_response
            
        except Exception as e:
            Backend.error(f"Error processing dynamic node chart: {str(e)}")
            return None

    def get_field_name_for_step(self, step: str, org_id: str, ticket_medium: TicketMedium) -> str:
        """Get the Elasticsearch field name for a given journey step using dynamic field resolution."""
        # Map journey step names to base field names
        field_mapping = {
            "intent": "intent",
            "sub_intents": "sub_intents",  # Array field for sub-intents
            "call_medium": "call_medium",
            "tag": "session_analysis.tags",
            "resolution_status": "session_analysis.resolution_status",
            "agent": "agent_id",
            "language": "language",
            "priority": "priority",
            "category": "category",
            "status": "status",
            "sentiment": "session_analysis.sentiment",
            "experiment_id": "experiment_id"
        }
        
        return field_mapping.get(step, step)

    def build_dynamic_node_chart_data(self, aggregations: dict, journey_steps: list, has_sub_intents: bool) -> dict:
        """Build node chart data from Elasticsearch aggregations based on journey steps."""
        nodes = []
        links = []
        node_id_map = {}
        current_node_id = 0
        
        # If we have sub_intents, we need to create sequential levels
        if has_sub_intents:
            # Find the sub_intents step index
            sub_intents_index = None
            for i, step in enumerate(journey_steps):
                if step in ["sub_intents"]:
                    sub_intents_index = i
                    break
                        
            if sub_intents_index is not None:
                # Get the sub_intents aggregation data from scripted metric
                sub_intents_agg_key = f"step_{sub_intents_index}_sub_intents"
                
                if sub_intents_agg_key in aggregations:
                    # The scripted metric now returns [positions, flows]
                    script_result = aggregations[sub_intents_agg_key].get('value', [])
                    
                    if isinstance(script_result, list) and len(script_result) == 2:
                        positions_data = script_result[0]
                        flows_data = script_result[1]
                    else:
                        # Fallback for old format
                        positions_data = aggregations[sub_intents_agg_key].get('value', {})
                        flows_data = {}
                    
                    # Check if positions_data is empty or has unexpected structure
                    if not positions_data:
                        return {"nodes": [], "links": []}
                    
                    if not isinstance(positions_data, dict):
                        return {"nodes": [], "links": []}
                    
                    # Create the intent node first
                    intent_node_key = f"intent_{sub_intents_index}"
                    if intent_node_key not in node_id_map:
                        node_id_map[intent_node_key] = current_node_id
                        nodes.append({
                            "id": current_node_id,
                            "name": "intent",
                            "level": sub_intents_index,
                            "value": 1
                        })
                        current_node_id += 1
                    
                    intent_node_id = node_id_map[intent_node_key]
                    
                    # Group data by position and value
                    positions = {}
                    for pos_key, count in positions_data.items():
                        if pos_key and '_' in pos_key:
                            parts = pos_key.split('_', 1)
                            if len(parts) == 2:
                                position = int(parts[0])
                                value = parts[1]
                                if position not in positions:
                                    positions[position] = {}
                                positions[position][value] = count
                    
                    # Create nodes for each position (only for values that actually exist at that position)
                    for position in sorted(positions.keys()):
                        level = sub_intents_index + position + 1  # Position 0 = level 1, position 1 = level 2, etc.
                        
                        for value, count in positions[position].items():
                            # Create node for this sub_intent at this position
                            node_key = f"sub_intents_{position}_{value}"
                            if node_key not in node_id_map:
                                node_id_map[node_key] = current_node_id
                                nodes.append({
                                    "id": current_node_id,
                                    "name": str(value),
                                    "level": level,
                                    "value": count
                                })
                                current_node_id += 1
                            
                            node_id = node_id_map[node_key]
                            
                            # Create links based on actual flows
                            if position == 0:
                                # Link from intent to position 0
                                links.append({
                                    "source": intent_node_id,
                                    "target": node_id,
                                    "value": count
                                })
                            else:
                                # Use the actual flow data to create links
                                prev_position = position - 1
                                flow_key = f"{prev_position}_{value}->{position}_{value}"
                                
                                # Look for any flow that ends with this value at this position
                                flow_count = 0
                                for flow, count in flows_data.items():
                                    if flow.endswith(f"->{position}_{value}"):
                                        flow_count += count
                                
                                if flow_count > 0:
                                    # Link from previous position to current position
                                    for prev_value, prev_count in positions.get(prev_position, {}).items():
                                        prev_node_key = f"sub_intents_{prev_position}_{prev_value}"
                                        if prev_node_key in node_id_map:
                                            prev_node_id = node_id_map[prev_node_key]
                                            # Only create link if there's actual flow
                                            if f"{prev_position}_{prev_value}->{position}_{value}" in flows_data:
                                                links.append({
                                                    "source": prev_node_id,
                                                    "target": node_id,
                                                    "value": flows_data[f"{prev_position}_{prev_value}->{position}_{value}"]
                                                })
        
        # Process aggregations recursively to build nodes and links for other steps
        def process_aggregation_level(agg_data, level, parent_node_id=None):
            nonlocal current_node_id
                        
            if level >= len(journey_steps):
                return
            
            step_name = journey_steps[level]
            
            # Skip sub_intents as we've already processed it
            if step_name in ["sub_intents"]:
                return
            
            # For the first level, we look for the full aggregation key
            if level == 0:
                agg_key = f"step_{level}_{step_name}"
                
                if agg_key not in agg_data:
                    return
                
                buckets = agg_data[agg_key].get('buckets', [])
            else:
                # For nested levels, we're already in the aggregation structure
                buckets = agg_data.get('buckets', [])

            for bucket in buckets:
                node_name = bucket['key']
                doc_count = bucket['doc_count']
                
                # Create node if it doesn't exist
                node_key = f"{level}_{node_name}"
                if node_key not in node_id_map:
                    node_id_map[node_key] = current_node_id
                    nodes.append({
                        "id": current_node_id,
                        "name": str(node_name) if node_name is not None else "null",
                        "level": level
                    })
                    current_node_id += 1
                
                node_id = node_id_map[node_key]
                
                # Create link from parent if exists
                if parent_node_id is not None:
                    links.append({
                        "source": parent_node_id,
                        "target": node_id,
                        "value": doc_count
                    })
                
                # Process next level if exists
                if level + 1 < len(journey_steps):
                    # Look for the next step's aggregation in the current bucket
                    next_step_name = journey_steps[level + 1]
                    next_agg_key = f"step_{level + 1}_{next_step_name}"
                    
                    if next_agg_key in bucket:
                        # If this is a sub_intents step, create sequential levels
                        if next_step_name in ["sub_intents"]:
                            # Handle nested sub_intents with scripted metric
                            script_result = bucket[next_agg_key].get('value', [])
                            if len(script_result) == 2:
                                positions_data = script_result[0]
                                flows_data = script_result[1]
                            else:
                                # Fallback for old format
                                positions_data = bucket[next_agg_key].get('value', {})
                                flows_data = {}
                            
                            # Group data by position and value
                            positions = {}
                            for pos_key, count in positions_data.items():
                                if pos_key and '_' in pos_key:
                                    parts = pos_key.split('_', 1)
                                    if len(parts) == 2:
                                        position = int(parts[0])
                                        value = parts[1]
                                        if position not in positions:
                                            positions[position] = {}
                                        positions[position][value] = count
                            
                            # Create nodes for each position (only for values that actually exist at that position)
                            for position in sorted(positions.keys()):
                                sub_level = level + position + 1  # Position 0 = level + 1, position 1 = level + 2, etc.
                                
                                for value, count in positions[position].items():
                                    # Create node for this sub_intent at this position
                                    sub_node_key = f"sub_intents_{position}_{value}"
                                    if sub_node_key not in node_id_map:
                                        node_id_map[sub_node_key] = current_node_id
                                        nodes.append({
                                            "id": current_node_id,
                                            "name": str(value),
                                            "level": sub_level,
                                            "value": count
                                        })
                                        current_node_id += 1
                                    
                                    sub_node_id = node_id_map[sub_node_key]
                                    
                                    # Create links based on actual flows
                                    if position == 0:
                                        # Link from parent to position 0
                                        links.append({
                                            "source": node_id,
                                            "target": sub_node_id,
                                            "value": count
                                        })
                                    else:
                                        # Use the actual flow data to create links
                                        prev_position = position - 1
                                        flow_key = f"{prev_position}_{value}->{position}_{value}"
                                        
                                        # Look for any flow that ends with this value at this position
                                        flow_count = 0
                                        for flow, count in flows_data.items():
                                            if flow.endswith(f"->{position}_{value}"):
                                                flow_count += count
                                        
                                        if flow_count > 0:
                                            # Link from previous position to current position
                                            for prev_value, prev_count in positions.get(prev_position, {}).items():
                                                prev_node_key = f"sub_intents_{prev_position}_{prev_value}"
                                                if prev_node_key in node_id_map:
                                                    prev_node_id = node_id_map[prev_node_key]
                                                    # Only create link if there's actual flow
                                                    if f"{prev_position}_{prev_value}->{position}_{value}" in flows_data:
                                                        links.append({
                                                            "source": prev_node_id,
                                                            "target": sub_node_id,
                                                            "value": flows_data[f"{prev_position}_{prev_value}->{position}_{value}"]
                                                        })
                        else:
                            # The nested aggregation is directly in the bucket
                            process_aggregation_level(bucket[next_agg_key], level + 1, node_id)
        
        # Start processing from the first level
        process_aggregation_level(aggregations, 0)
        
        return {
            "nodes": nodes,
            "links": links
        }

    def extract_ticket_ids_from_node_chart(self, node_chart_response, org_id, filter_params, index, journey_steps):
        """Extract ticket IDs from node chart data by querying Elasticsearch for tickets that match the journey flow."""
        try:
            # Extract journey flow from node chart data
            chart_data = node_chart_response.get('data', {}).get('chart_data', {})
            nodes = chart_data.get('nodes', [])
            
            # Build the base query using the tickets service
            base_query = tickets_service._build_query(filter_params, org_id)
            
            # Add filters based on the journey nodes if they exist
            if nodes:
                # Group nodes by level and step
                nodes_by_level = {}
                for node in nodes:
                    level = node.get('level', 0)
                    if level not in nodes_by_level:
                        nodes_by_level[level] = []
                    nodes_by_level[level].append(node.get('name', ''))
                                
                # Add filters for each step based on the nodes
                for level, node_names in nodes_by_level.items():
                    if level < len(journey_steps):
                        step = journey_steps[level]
                        field_name = self.get_field_name_for_step(step, org_id, filter_params.ticket_medium)
                        
                        # Filter out null and empty values
                        valid_names = [name for name in node_names if name and name != 'null' and name != 'unknown']
                        
                        if valid_names:
                            # Special handling for sub_intents - we need to check if any of the values exist in the array
                            if step == "sub_intents":
                                Backend.info(f"Adding sub_intents filter for: {valid_names}")
                                # For sub_intents, we need to check if any of the values exist in the array field
                                # Use a terms query with the sub_intents field
                                filter_query = {
                                    "terms": {
                                        "sub_intents": valid_names
                                    }
                                }
                                base_query["query"]["bool"]["must"].append(filter_query)
                            else:
                                # For other fields, use the standard terms query
                                filter_query = {
                                    "terms": {
                                        field_name: valid_names
                                    }
                                }
                                base_query["query"]["bool"]["must"].append(filter_query)
                        
            # Update pagination and sorting
            base_query["size"] = filter_params.items_per_page
            base_query["from"] = (filter_params.page - 1) * filter_params.items_per_page
            base_query["_source"] = ["call_id", "created_at", "intent", "sub_intents", "call_medium", "session_analysis.resolution_status", "duration_seconds", "tags", "agent_id", "language", "priority", "category", "status"]
            base_query["sort"] = [{"created_at": {"order": "desc"}}]

            # Execute the query
            response = elastic_client.client.search(index=index, body=base_query)
            
            if not response or 'hits' not in response:
                return {
                    "ticket_ids": [],
                    "pagination": {
                        "total": 0,
                        "page": filter_params.page,
                        "items_per_page": filter_params.items_per_page,
                        "total_pages": 0,
                        "has_next": False,
                        "has_previous": False,
                    }
                }

            # Extract ticket IDs and metadata
            hits = response['hits']['hits']
            total = response['hits']['total']['value'] if isinstance(response['hits']['total'], dict) else response['hits']['total']
            
            ticket_ids = []
            for hit in hits:
                source = hit['_source']
                ticket_data = {
                    "id": source.get("call_id", hit['_id']),
                    "created_at": source.get("created_at"),
                    "duration_seconds": source.get("duration_seconds")
                }
                
                # Add journey step data dynamically
                for step in journey_steps:
                    field_name = self.get_field_name_for_step(step, org_id, filter_params.ticket_medium)
                    if '.' in field_name:
                        # Handle nested fields
                        parts = field_name.split('.')
                        value = source
                        for part in parts:
                            if isinstance(value, dict):
                                value = value.get(part, {})
                            else:
                                value = None
                                break
                        ticket_data[step] = value
                    else:
                        ticket_data[step] = source.get(field_name)
                
                ticket_ids.append(ticket_data)

            # Calculate pagination
            total_pages = (total + filter_params.items_per_page - 1) // filter_params.items_per_page
            has_next = filter_params.page < total_pages
            has_previous = filter_params.page > 1

            return {
                "ticket_ids": ticket_ids,
                "pagination": {
                    "total": total,
                    "page": filter_params.page,
                    "items_per_page": filter_params.items_per_page,
                    "total_pages": total_pages,
                    "has_next": has_next,
                    "has_previous": has_previous,
                }
            }

        except Exception as e:
            Backend.error(f"Error extracting ticket IDs from node chart: {str(e)}")
            return {
                "ticket_ids": [],
                "pagination": {
                    "total": 0,
                    "page": filter_params.page,
                    "items_per_page": filter_params.items_per_page,
                    "total_pages": 0,
                    "has_next": False,
                    "has_previous": False,
                }
            }


# Create a singleton instance
journey_service = JourneyService()
