from session_analysis.billing.doordash.main import (
    PRICING as DOORDASH_PRICING,
)
from session_analysis.billing.doordash.main import (
    BillingSKU as DoorDashBillingSKU,
)
from session_analysis.billing.doordash.main import (
    compute_billing_sku as doordash_compute_billing_sku,
)

# format for custom billing logic 
CUSTOM_BILLING_ORGS = {
    "ffd8583a-5fa8-4d1d-bcfb-ba01e64a04db": doordash_compute_billing_sku,
}

# Mapping of org_id to PRICING dict for billing_cost_usd computation
CUSTOM_BILLING_PRICING = {
    "ffd8583a-5fa8-4d1d-bcfb-ba01e64a04db": DOORDASH_PRICING,
}

# Mapping of org_id to BillingSKU enum for type conversion
CUSTOM_BILLING_SKU_ENUMS = {
    "ffd8583a-5fa8-4d1d-bcfb-ba01e64a04db": DoorDashBillingSKU,
}
