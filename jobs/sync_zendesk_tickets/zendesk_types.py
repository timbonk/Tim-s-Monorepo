from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional


@dataclass
class CustomField:
    id: int
    value: str

@dataclass
class TicketObject:
    """
    API response has these fields:
    ['allow_attachments', 'allow_channelback', 'assignee_id', 'brand_id', 'collaborator_ids', 'created_at', 'custom_fields', 'custom_status_id', 'description', 'due_at', 'email_cc_ids', 'encoded_id', 'external_id', 'fields', 'follower_ids', 'followup_ids', 'forum_topic_id', 'from_messaging_channel', 'generated_timestamp', 'group_id', 'has_incidents', 'id', 'is_public', 'organization_id', 'priority', 'problem_id', 'raw_subject', 'recipient', 'requester_id', 'satisfaction_rating', 'sharing_agreement_ids', 'status', 'subject', 'submitter_id', 'tags', 'ticket_form_id', 'type', 'updated_at', 'url', 'via']
    """
    allow_attachments: bool
    allow_channelback: bool
    assignee_id: Optional[int]
    brand_id: Optional[int]
    collaborator_ids: List[int]
    # collaborators: List[CollaboratorObject]  Not there in the ticket response. Will need to fetch collaborators separately if we want to add.
    created_at: datetime
    custom_fields: List[CustomField]
    custom_status_id: Optional[int]
    description: Optional[str]
    due_at: Optional[datetime]
    email_cc_ids: List[int]
    encoded_id: str # This field is there in the ticket response but not there in the TicketObject schema in zendesk's OpenAPI spec.
    external_id: Optional[str]
    fields: List[CustomField] # This field is there in the ticket response but not there in the TicketObject schema in zendesk's OpenAPI spec.
    follower_ids: List[int]
    followup_ids: List[int]
    forum_topic_id: Optional[int]
    from_messaging_channel: bool
    generated_timestamp: int
    group_id: Optional[int]
    has_incidents: bool
    id: int
    is_public: bool
    organization_id: Optional[int]
    priority: Optional[str]  # Enum: urgent, high, normal, low
    problem_id: Optional[int]
    raw_subject: str
    recipient: Optional[str]
    requester_id: int
    satisfaction_rating: Optional[Any]
    sharing_agreement_ids: List[int]
    status: str  # Enum: new, open, pending, hold, solved, closed
    subject: str
    submitter_id: int
    tags: List[str]
    ticket_form_id: Optional[int]
    type: Optional[str]  # Enum: problem, incident, question, task
    updated_at: datetime
    url: str
    via: Optional[Any]

@dataclass
class Attachment:
    filename: Optional[str]
    content_type: Optional[str]
    size: Optional[int]
    url: Optional[str]

@dataclass
class EmailParticipant:
    email: Optional[str]
    name: Optional[str]

@dataclass
class MessageObject:
    id: int
    type: str
    author_id: int
    body: str
    html_body: str
    plain_body: str
    public: bool
    attachments: List[Dict]  # Will map to Attachment
    created_at: datetime
    via: Dict
    metadata: Dict
    
    def to_email_format(self) -> Dict:
        """Convert message to email format for elastic"""
        created_timestamp = int(self.created_at.timestamp() * 1000)
        
        # Determine role based on multiple factors
        if 'Postman' in str(self.metadata.get('system', {}).get('client', '')):
            role = 'bot'  # System-generated messages via API
        elif self.via.get('channel') == 'api':
            role = 'assistant'  # API responses (likely automated/AI)
        elif self.via.get('channel') == 'email':
            role = 'user'  # Customer email messages
        else:
            role = 'unknown'  # Default for unknown cases
        
        # Extract CC and BCC from via if they exist
        cc_list = []
        if self.via.get('source', {}).get('to', {}).get('email_ccs'):
            for cc in self.via['source']['to']['email_ccs']:
                cc_list.append({
                    'email': None,  # You'll need to get this from somewhere
                    'name': None
                })

        # Convert attachments
        attachment_list = []
        for attachment in self.attachments:
            attachment_list.append({
                'filename': attachment.get('filename'),
                'content_type': attachment.get('content_type'),
                'size': attachment.get('size'),
                'url': attachment.get('url')
            })

        return {
            'content': {
                'body': self.body
            },
            'role': role,
            'tool_call_id': None,
            'tool_calls': {},
            'timestamp': created_timestamp,
            'cc': cc_list,
            'bcc': [],
            'attachments': attachment_list
        }    
