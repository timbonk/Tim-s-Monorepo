"""
Twilio Subaccount Migration Service

Reusable logic for migrating phone numbers from main Twilio account to org subaccounts.

Usage:
    # From code
    from agents.migration_service import migrate_org_numbers, migrate_single_number
    
    result = migrate_org_numbers(org_id="...")
    result = migrate_single_number(phone_number="+15551234567")
"""
import time
import traceback
from dataclasses import dataclass, field
from typing import List, Optional

from accounts.models import OrgConfig
from logger import Backend
from twilio.rest import Client
from shared.utils.vault import get_secret

from agents.livekit_utils import update_outbound_trunk_address_sync, get_outbound_trunk_info_sync
from agents.models import MobileNumbers
from agents.types import PhoneNumberProvider


@dataclass
class MigrationResult:
    """Result of a single phone number migration."""
    success: bool
    phone_number: str
    error: Optional[str] = None
    skipped: bool = False
    skip_reason: Optional[str] = None


def is_uk_number(phone_number: str) -> bool:
    """Check if phone number is a UK number (starts with +44)."""
    return phone_number.startswith("+44")


def is_supported_for_subaccount(phone_number: str) -> bool:
    """Check if phone number can be migrated to subaccount.
    
    UK numbers require regulatory bundles tied to main account,
    so they cannot be migrated.
    """
    if is_uk_number(phone_number):
        return False
    return True


def _get_parent_twilio_client() -> Client:
    """Create a Twilio client using parent account credentials."""
    account_sid = get_secret("TWILIO_ACCOUNT_SID")
    auth_token = get_secret("TWILIO_AUTH_TOKEN")
    return Client(account_sid, auth_token)


def _get_subaccount_client(twilio_config: dict) -> Client:
    """Create a Twilio client scoped to a subaccount."""
    sub_sid = twilio_config["subaccount_sid"]
    auth_token = get_secret(twilio_config["auth_token_secret_name"])
    return Client(sub_sid, auth_token)


def migrate_single_number(
    phone_number: str,
    org_id: Optional[str] = None,
    dry_run: bool = False,
) -> MigrationResult:
    """
    Migrate a single phone number to org's Twilio subaccount.
    
    Steps:
    1. Verify number exists and is active (skip if not)
    2. Check if UK number (skip - not supported)
    3. Check if already migrated (skip if yes)
    4. Verify org has subaccount (skip if not)
    5. Transfer number to subaccount in Twilio
    6. Associate with org's SIP trunk
    7. Update LiveKit outbound trunk address
    8. Set migrated_to_subaccount = True
    
    Args:
        phone_number: The phone number to migrate (E.164 format, e.g., +15551234567)
        org_id: Optional org_id filter (if not provided, looks up from MobileNumbers)
        dry_run: If True, preview changes without executing
    
    Returns:
        MigrationResult with success/failure/skip status.
    """
    with Backend.context(category="twilio-migration", phone_number=phone_number, org_id=org_id or "unknown"):
        return _migrate_single_number_impl(phone_number, org_id, dry_run)


def _migrate_single_number_impl(
    phone_number: str,
    org_id: Optional[str],
    dry_run: bool,
) -> MigrationResult:
    """Internal implementation of migrate_single_number."""
    Backend.info(f"Starting migration dry_run={dry_run}")
    
    # 1. Look up MobileNumbers record
    try:
        filters = {"number": phone_number, "active": True}
        if org_id:
            filters["org_id"] = org_id
        mobile_number = MobileNumbers.objects.get(**filters)
    except MobileNumbers.DoesNotExist:
        Backend.info("Skipping: not found or not active")
        return MigrationResult(
            success=False,
            phone_number=phone_number,
            skipped=True,
            skip_reason="Not found or not active"
        )
    
    # Update context with actual org_id from the mobile number
    Backend.set_context(org_id=mobile_number.org_id)
    
    # 2. Check if UK number
    if not is_supported_for_subaccount(phone_number):
        Backend.info("Skipping: UK number not supported for subaccount")
        return MigrationResult(
            success=False,
            phone_number=phone_number,
            skipped=True,
            skip_reason="UK number (+44) not supported for subaccount migration"
        )
    
    # 3. Check if already migrated
    if mobile_number.migrated_to_subaccount:
        Backend.info("Skipping: already migrated")
        return MigrationResult(
            success=False,
            phone_number=phone_number,
            skipped=True,
            skip_reason="Already migrated to subaccount"
        )
    
    # 4. Check if Twilio provider (only migrate Twilio numbers)
    if mobile_number.provider != PhoneNumberProvider.TWILIO:
        Backend.info(f"Skipping: not a Twilio number (provider={mobile_number.provider})")
        return MigrationResult(
            success=False,
            phone_number=phone_number,
            skipped=True,
            skip_reason=f"Not a Twilio number (provider={mobile_number.provider})"
        )
    
    # 5. Get OrgConfig and verify subaccount exists
    try:
        org_config = OrgConfig.objects.get(org_id=mobile_number.org_id)
    except OrgConfig.DoesNotExist:
        Backend.info("Skipping: OrgConfig not found")
        return MigrationResult(
            success=False,
            phone_number=phone_number,
            skipped=True,
            skip_reason=f"OrgConfig not found for org_id={mobile_number.org_id}"
        )
    
    twilio_config = org_config.twilio_config or {}
    subaccount_sid = twilio_config.get("subaccount_sid")
    
    if not subaccount_sid:
        Backend.info("Skipping: org has no subaccount")
        return MigrationResult(
            success=False,
            phone_number=phone_number,
            skipped=True,
            skip_reason="Org has no Twilio subaccount configured"
        )
    
    termination_domain = twilio_config.get("termination_domain")
    sip_trunk_sid = twilio_config.get("sip_trunk_sid")
    
    if not all([termination_domain, sip_trunk_sid]):
        Backend.info("Skipping: org twilio_config incomplete")
        return MigrationResult(
            success=False,
            phone_number=phone_number,
            skipped=True,
            skip_reason="Org twilio_config incomplete (missing termination_domain or sip_trunk_sid)"
        )
    
    if dry_run:
        Backend.info(f"DRY RUN - Would migrate to subaccount={subaccount_sid}")
        return MigrationResult(
            success=True,
            phone_number=phone_number,
            skipped=False,
            skip_reason=f"DRY RUN: Would migrate to subaccount={subaccount_sid}"
        )
    
    try:
        parent_client = _get_parent_twilio_client()
        sub_client = _get_subaccount_client(twilio_config)
        
        # 6. Find number - check parent first, then subaccount (for resumability)
        number_in_parent = False
        number_sid = None
        
        incoming_numbers = parent_client.incoming_phone_numbers.list(phone_number=phone_number)
        if incoming_numbers:
            number_in_parent = True
            number_sid = incoming_numbers[0].sid
            Backend.info(f"Found number in parent account sid={number_sid}")
        else:
            # Check if already in subaccount (previous run may have transferred but failed later)
            sub_numbers = sub_client.incoming_phone_numbers.list(phone_number=phone_number)
            if sub_numbers:
                number_sid = sub_numbers[0].sid
                Backend.info(f"Number already in subaccount (resuming) sid={number_sid}")
            else:
                Backend.info("Skipping: not found in parent or subaccount")
                return MigrationResult(
                    success=False,
                    phone_number=phone_number,
                    skipped=True,
                    skip_reason="Number not found in Twilio parent or subaccount"
                )
        
        # 7. Transfer number to subaccount (skip if already there)
        if number_in_parent:
            Backend.info(f"Transferring to subaccount={subaccount_sid}")
            parent_client.incoming_phone_numbers(number_sid).update(
                account_sid=subaccount_sid
            )
            Backend.info("Successfully transferred to subaccount")
            
            # Wait for number to appear in subaccount
            max_retries = 3
            sub_numbers = None
            for attempt in range(max_retries):
                sub_numbers = sub_client.incoming_phone_numbers.list(phone_number=phone_number)
                if sub_numbers:
                    number_sid = sub_numbers[0].sid
                    break
                Backend.info(f"Number not yet visible in subaccount, waiting 1s (attempt {attempt + 1}/{max_retries})")
                time.sleep(1)
            
            if not sub_numbers:
                Backend.warning(f"Could not find number in subaccount after transfer (tried {max_retries} times)")
                return MigrationResult(
                    success=False,
                    phone_number=phone_number,
                    error="Number not visible in subaccount after transfer"
                )
        
        # 8. Associate with SIP trunk (check if already associated)
        trunk_numbers = sub_client.trunking.v1.trunks(sip_trunk_sid).phone_numbers.list()
        already_associated = any(tn.phone_number == phone_number for tn in trunk_numbers)
        
        if already_associated:
            Backend.info(f"Already associated with SIP trunk={sip_trunk_sid}")
        else:
            Backend.info(f"Associating with SIP trunk={sip_trunk_sid}")
            sub_client.trunking.v1.trunks(sip_trunk_sid).phone_numbers.create(
                phone_number_sid=number_sid
            )
            Backend.info("Successfully associated with SIP trunk")

        
        # 9. Update LiveKit outbound trunk address (check current address first)
        if mobile_number.outbound_trunk_sid:
            trunk_info = get_outbound_trunk_info_sync(mobile_number.outbound_trunk_sid)
            if trunk_info:
                current_address = trunk_info.address
                if current_address == termination_domain:
                    Backend.info(f"LiveKit trunk address already correct: {current_address}")
                else:
                    Backend.info(f"Updating LiveKit trunk from {current_address} to {termination_domain}")
                    update_outbound_trunk_address_sync(
                        trunk_id=mobile_number.outbound_trunk_sid,
                        new_address=termination_domain
                    )
                    Backend.info("Successfully updated LiveKit trunk address")
            else:
                Backend.error(f"Could not fetch LiveKit trunk info for {mobile_number.outbound_trunk_sid}")
                return MigrationResult(
                    success=False,
                    phone_number=phone_number,
                    error=f"LiveKit trunk not found: {mobile_number.outbound_trunk_sid}"
                )
        else:
            Backend.warning("No outbound_trunk_sid, skipping LiveKit update")
        
        # 10. Mark as migrated in DB
        mobile_number.migrated_to_subaccount = True
        mobile_number.save(update_fields=["migrated_to_subaccount"])
        Backend.info("Successfully migrated")
        
        return MigrationResult(
            success=True,
            phone_number=phone_number
        )
        
    except Exception as e:
        Backend.error(f"Failed to migrate: {str(e)}")
        return MigrationResult(
            success=False,
            phone_number=phone_number,
            error=str(e)
        )


def migrate_org_numbers(
    org_id: str,
    dry_run: bool = False,
) -> List[MigrationResult]:
    """
    Migrate all active, non-migrated phone numbers for an org.
    
    1. Verify org has subaccount (fail if not)
    2. Get all active MobileNumbers where migrated_to_subaccount=False
    3. For each number: call migrate_single_number()
    
    Args:
        org_id: The organization ID to migrate numbers for
        dry_run: If True, preview changes without executing
    
    Returns:
        List of MigrationResults for each number.
    """
    with Backend.context(category="twilio-migration", org_id=org_id):
        Backend.info(f"Starting org migration dry_run={dry_run}")
        
        # Check org has subaccount
        try:
            org_config = OrgConfig.objects.get(org_id=org_id)
        except OrgConfig.DoesNotExist:
            Backend.error("OrgConfig not found")
            return [MigrationResult(
                success=False,
                phone_number="N/A",
                error=f"OrgConfig not found for org_id={org_id}"
            )]
        
        twilio_config = org_config.twilio_config or {}
        
        # Validate all required twilio_config fields are present
        required_fields = ["subaccount_sid", "sip_trunk_sid", "termination_domain", "messaging_service_sid"]
        missing_fields = [f for f in required_fields if not twilio_config.get(f)]
        
        if missing_fields:
            Backend.error(f"Missing twilio_config fields: {missing_fields}")
            return [MigrationResult(
                success=False,
                phone_number="N/A",
                error=f"Org missing required twilio_config fields: {missing_fields}. Run 'Bootstrap Twilio subaccount' action first."
            )]
        
        # Get all active, non-migrated, Twilio numbers for this org
        numbers_to_migrate = MobileNumbers.objects.filter(
            org_id=org_id,
            active=True,
            migrated_to_subaccount=False,
            provider=PhoneNumberProvider.TWILIO,
        )
        
        if not numbers_to_migrate.exists():
            Backend.info("No numbers to migrate")
            return []
        
        Backend.info(f"Found {numbers_to_migrate.count()} numbers to migrate")
        
        results: List[MigrationResult] = []
        
        # Migrate each number
        for mobile_number in numbers_to_migrate:
            result = migrate_single_number(
                phone_number=mobile_number.number,
                org_id=org_id,
                dry_run=dry_run,
            )
            results.append(result)
        
        # Summary
        success_count = sum(1 for r in results if r.success and not r.skipped)
        skip_count = sum(1 for r in results if r.skipped)
        fail_count = sum(1 for r in results if not r.success and not r.skipped)
        Backend.info(f"Org migration complete: success={success_count}, skipped={skip_count}, failed={fail_count}")
    
    return results


def assign_org_messaging_service(
    org_id: str,
    dry_run: bool = False,
) -> List[MigrationResult]:
    """
    Assign all migrated phone numbers to org's messaging service (for SMS).
    
    This is a standalone operation, decoupled from the main migration.
    Only processes numbers that are already migrated to subaccount.
    
    Args:
        org_id: The organization ID
        dry_run: If True, preview changes without executing
    
    Returns:
        List of MigrationResults.
    """
    with Backend.context(category="twilio-messaging", org_id=org_id):
        Backend.info("Starting messaging service assignment")
        
        results: List[MigrationResult] = []
        
        # Validate org exists
        try:
            org_config = OrgConfig.objects.get(org_id=org_id)
        except OrgConfig.DoesNotExist:
            Backend.error("OrgConfig not found")
            return [MigrationResult(
                success=False,
                phone_number="N/A",
                error=f"OrgConfig not found for org_id={org_id}"
            )]
        
        # Validate org has subaccount and messaging service
        twilio_config = org_config.twilio_config or {}
        subaccount_sid = twilio_config.get("subaccount_sid")
        messaging_service_sid = twilio_config.get("messaging_service_sid")
        
        if not subaccount_sid:
            Backend.error("Org has no subaccount configured")
            return [MigrationResult(
                success=False,
                phone_number="N/A",
                error="Org has no Twilio subaccount configured"
            )]
        
        if not messaging_service_sid:
            Backend.error("Org has no messaging_service_sid configured")
            return [MigrationResult(
                success=False,
                phone_number="N/A",
                error="Org has no messaging_service_sid configured"
            )]
        
        # Get all migrated Twilio numbers for this org
        migrated_numbers = MobileNumbers.objects.filter(
            org_id=org_id,
            active=True,
            migrated_to_subaccount=True,
            provider=PhoneNumberProvider.TWILIO,
        )
        
        if not migrated_numbers.exists():
            Backend.info("No migrated numbers found")
            return []
        
        Backend.info(f"Found {migrated_numbers.count()} migrated numbers")
        
        if dry_run:
            return [MigrationResult(
                success=True,
                phone_number=mn.number,
                skip_reason=f"DRY RUN: Would assign to messaging service {messaging_service_sid}"
            ) for mn in migrated_numbers]
        
        sub_client = _get_subaccount_client(twilio_config)
        
        for mobile_number in migrated_numbers:
            phone_number = mobile_number.number
            Backend.set_context(phone_number=phone_number)
            try:
                # Get number SID in subaccount
                numbers = sub_client.incoming_phone_numbers.list(phone_number=phone_number)
                if not numbers:
                    results.append(MigrationResult(
                        success=False,
                        phone_number=phone_number,
                        skipped=True,
                        skip_reason="Number not found in subaccount"
                    ))
                    continue
                
                number_sid = numbers[0].sid
                
                # Check if already assigned to messaging service
                try:
                    existing = sub_client.messaging.services(messaging_service_sid).phone_numbers.list()
                    already_assigned = any(pn.phone_number == phone_number for pn in existing)
                    if already_assigned:
                        Backend.info("Already assigned to messaging service")
                        results.append(MigrationResult(
                            success=True,
                            phone_number=phone_number,
                            skipped=True,
                            skip_reason="Already assigned to messaging service"
                        ))
                        continue
                except Exception:
                    pass  # If check fails, try to assign anyway
                
                # Assign to messaging service
                sub_client.messaging.services(messaging_service_sid).phone_numbers.create(
                    phone_number_sid=number_sid
                )
                
                Backend.info(f"Assigned to messaging service {messaging_service_sid}")
                results.append(MigrationResult(
                    success=True,
                    phone_number=phone_number
                ))
                
            except Exception as e:
                # Check if error is "already assigned"
                if "already" in str(e).lower():
                    Backend.info("Already assigned (caught error)")
                    results.append(MigrationResult(
                        success=True,
                        phone_number=phone_number,
                        skipped=True,
                        skip_reason="Already assigned to messaging service"
                    ))
                else:
                    Backend.error(f"Failed to assign: {str(e)}")
                    results.append(MigrationResult(
                        success=False,
                        phone_number=phone_number,
                        error=str(e)
                    ))
        
        # Summary
        success_count = sum(1 for r in results if r.success and not r.skipped)
        skip_count = sum(1 for r in results if r.skipped)
        fail_count = sum(1 for r in results if not r.success and not r.skipped)
        Backend.info(f"Assignment complete: assigned={success_count}, skipped={skip_count}, failed={fail_count}")
        
        return results

