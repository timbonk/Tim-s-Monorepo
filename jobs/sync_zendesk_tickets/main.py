import asyncio
import traceback
from datetime import datetime, timedelta, timezone
from typing import Optional, Sequence, Set

from constants import EMAIL_INDEX_PREFIX
from elastic.client import ElasticClient
from elastic.mapping import ElasticMapping
from logger import GlobalLogger

from .custom_mappings.mappings import CustomMappingManager
from .internal_apis import InternalAPI
from .zendesk import Zendesk


async def main(
    lookback_days: int = 3,
    org_ids: Optional[Sequence[str]] = None,
    start_datetime: Optional[datetime] = None,
    end_datetime: Optional[datetime] = None,
):
    GlobalLogger.info("Starting Zendesk ticket sync")
    try:
        # Initialize APIs
        internal_api = InternalAPI()
        elastic_client = ElasticClient()
        
        # Get authentication info for customers that allow Zendesk sync
        auth_info_response = await internal_api.get_auth_info()
        
        # Handle both direct list and dictionary with zendesk_auth_info
        if isinstance(auth_info_response, dict):
            auth_info_list = auth_info_response.get('zendesk_auth_info', [])
        else:
            auth_info_list = auth_info_response
            
        if not isinstance(auth_info_list, list):
            GlobalLogger.error(f"Could not get auth info list from response: {type(auth_info_response)}")
            return
            
        if not auth_info_list:
            GlobalLogger.error("No Zendesk auth info found")
            return
            
        GlobalLogger.info(f"Processing {len(auth_info_list)} organizations")

        MAPPING_TYPE = 'email'
        
        # Get email mapping from agents
        mapping = await internal_api.get_mapping(MAPPING_TYPE)

        # Rate limiting settings
        BATCH_SIZE = 100  # Process this many tickets before pausing
        PAUSE_DURATION = 30  # Pause for this many seconds

        org_filter: Optional[Set[str]] = set(org_ids) if org_ids else None

        # Establish time window
        window_end = (end_datetime or datetime.now(timezone.utc)).astimezone(
            timezone.utc
        )
        if start_datetime:
            window_start = start_datetime.astimezone(timezone.utc)
        else:
            window_start = window_end - timedelta(days=lookback_days)

        if window_start > window_end:
            raise ValueError("start_datetime must be before end_datetime")

        # Process each set of auth credentials
        for auth_info in auth_info_list:
            try:
                subdomain = auth_info['subdomain']
                access_token = auth_info['access_token']
                org_id = auth_info.get('org_id')

                if org_filter and org_id not in org_filter:
                    continue

                index = f'{EMAIL_INDEX_PREFIX}{org_id}'

                GlobalLogger.info(f"Processing subdomain: {subdomain}, index: {index}")

                # Initialize ZendeskAPI with current auth credentials
                zendesk = Zendesk(subdomain=subdomain, access_token=access_token)

                # Get all tickets (with pagination)
                page = 1
                all_recent_tickets = []
                found_old_tickets = False
                processed_ticket_count = 0

                while True and not found_old_tickets:
                    GlobalLogger.info(f"Looking through tickets on page {page}")
                    # Check if we need to pause for rate limiting
                    if processed_ticket_count >= BATCH_SIZE:
                        GlobalLogger.info(f"Processed {processed_ticket_count} tickets. Pausing for {PAUSE_DURATION} seconds to avoid rate limits...")
                        await asyncio.sleep(PAUSE_DURATION)
                        processed_ticket_count = 0
                        GlobalLogger.info("Resuming ticket processing")

                    tickets = await zendesk.get_tickets(page=page, created_after=window_start)

                    if not tickets:
                        break

                    # Check each ticket's creation date
                    current_page_tickets = []
                    for ticket in tickets:
                        # Parse the created_at date with timezone info
                        created_at = datetime.fromisoformat(ticket['created_at'].replace('Z', '+00:00')).astimezone(timezone.utc)

                        # Skip tickets newer than the selected window end (if provided)
                        if created_at > window_end:
                            continue

                        # If this ticket is older than our cutoff, we've gone too far back
                        if created_at < window_start:
                            found_old_tickets = True
                            GlobalLogger.info(f"Found tickets older than window start, stopping pagination at page {page}")
                            break

                        current_page_tickets.append(ticket)

                    # Add only the recent tickets from this page
                    all_recent_tickets.extend(current_page_tickets)

                    # If we found old tickets and no current page tickets, break
                    if found_old_tickets and not current_page_tickets:
                        break

                    # If we have current page tickets, process them
                    if current_page_tickets:
                        # Get ticket IDs for this page's recent tickets
                        ticket_ids = [ticket['id'] for ticket in current_page_tickets]

                        # Get all messages for these tickets
                        messages = await zendesk.get_ticket_messages(ticket_ids)

                        # Increment our processed ticket counter
                        processed_ticket_count += len(current_page_tickets)

                        # Collect tickets for this page
                        page_tickets = []

                        # Convert tickets to ticket objects and then to email tickets
                        for ticket in [zendesk._convert_to_ticket_object(ticket) for ticket in current_page_tickets]:
                            email_ticket = {}
                            properties = mapping['mappings']['properties']

                            # Define manual field mappings
                            manual_mappings = {
                                'id': 'id',  # required to set elastic id
                                'conversation_id': 'id',  # Zendesk ID -> conversation_id
                                'ticket_type': 'type',  # type -> ticket_type
                            }

                            # Define fields to include in metadata
                            metadata_fields = [
                                'allow_attachments',
                                'allow_channelback',
                                'assignee_id',
                                'brand_id',
                                'due_at',
                                'email_cc_ids',
                                'forum_topic_id',
                                'from_messaging_channel',
                                'generated_timestamp',
                                'group_id',
                                'has_incidents',
                                'is_public',
                                'organization_id',
                                'priority',
                                'problem_id',
                                'raw_subject',
                                'recipient',
                                'satisfaction_rating',
                                'url',
                                'via'
                            ]

                            # Add messages to the ticket first (we need it for duration calc)
                            ticket_messages = messages.get(ticket.id, [])
                            email_ticket['messages'] = ticket_messages

                            # Calculate duration using last message timestamp if available
                            if ticket_messages:
                                last_message_time = ticket_messages[-1]['timestamp']  # Already in epoch_millis
                                created_time = int(ticket.created_at.timestamp() * 1000)
                                # Convert from milliseconds to seconds
                                duration = int((last_message_time - created_time) / 1000)  # Convert to seconds
                            else:
                                # Fallback to using updated_at if no messages
                                duration = int((ticket.updated_at - ticket.created_at).total_seconds())

                            # Add computed fields
                            email_ticket['duration_seconds'] = duration
                            email_ticket['finished_at'] = last_message_time if ticket_messages else int(ticket.updated_at.timestamp() * 1000)

                            # Get email_from from ticket.via
                            if ticket.via and ticket.via.get('source', {}).get('from'):
                                email_from = ticket.via['source']['from']
                                email_ticket['email_from'] = {
                                    'email': email_from.get('address'),
                                    'name': email_from.get('name')
                                }

                            # Get email_to from ticket.via
                            if ticket.via and ticket.via.get('source', {}).get('to'):
                                email_to = ticket.via['source']['to']
                                email_ticket['email_to'] = {
                                    'email': email_to.get('address'),
                                    'name': email_to.get('name')
                                }

                            # Map Zendesk status to our status
                            zendesk_status = ticket.status.lower() if ticket.status else 'pending'
                            status_mapping = {
                                'solved': 'closed', # Issue has been addressed; ticket can be reopened if needed.
                                'open': 'processing', # Ticket is actively being worked on by an agent.
                                'new': 'pending', # Ticket is newly created and not yet assigned or viewed.
                                'hold': 'processing', # Ticket is on hold due to waiting for third-party input or an external process.
                                'closed': 'closed', # Ticket is finalized, archived, and no longer editable
                                'pending': 'processing' # Waiting for a response from the requester or customer.
                            }
                            email_ticket['status'] = status_mapping.get(zendesk_status, 'pending')

                            # Build the ticket structure based on mapping
                            ElasticMapping.build_structure(
                                ticket,
                                properties,
                                email_ticket,
                                manual_mappings,
                                metadata_fields
                            )

                            # Check if this org has custom mappings
                            if CustomMappingManager.has_custom_mapping(org_id):
                                # Apply group mapping if this org has it
                                if CustomMappingManager.has_custom_mapping(org_id, 'group'):
                                    CustomMappingManager.apply_mapping(
                                        org_id,
                                        email_ticket,
                                        'group_id',
                                        'group'
                                    )
                                else:
                                    email_ticket['group'] = "Unknown Group"

                            page_tickets.append(email_ticket)

                        if page_tickets:
                            try:
                                await elastic_client.bulk_index(
                                    index=index,
                                    docs=page_tickets,
                                    mapping=mapping
                                )
                                GlobalLogger.info(f"Bulk inserted {len(page_tickets)} tickets for page {page}")
                            except Exception as e:
                                error_message = (
                                    f"[Zendesk sync] Failed to bulk insert {len(page_tickets)} tickets for {subdomain} page {page}. "
                                    f"Error: {e}\nTraceback: {traceback.format_exc()}"
                                )
                                pagination_error = "InvalidPaginationDepth" in str(e) and "Pagination requests using Offset Pagination are limited" in str(e)

                                if page == 1 and not pagination_error:
                                    GlobalLogger.critical(error_message)
                                else:
                                    GlobalLogger.error(error_message)
                                continue

                    page += 1

                # Log the total number of tickets processed for this organization
                GlobalLogger.info(f"Processed a total of {len(all_recent_tickets)} tickets for {subdomain}")

            except KeyError as e:
                GlobalLogger.critical(f"Missing required field in auth info: {e}\nTraceback: {traceback.format_exc()}")
                continue
            except Exception as e:
                GlobalLogger.critical(f"Error processing subdomain {subdomain}: {e}\nTraceback: {traceback.format_exc()}")
                continue
        
    except Exception as e:
        GlobalLogger.critical(f"Error in main process: {e}\nTraceback: {traceback.format_exc()}")

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())


