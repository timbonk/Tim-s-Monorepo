export interface PublishSharedPolicyArgsIface {
  templateId: string;
  versionId: string;
  orgId: string;
  policyType: string;
  blocksSnapshot: Record<string, unknown>;
  runtimeConditionExpr?: string;
}
