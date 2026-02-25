export interface GenerateSubintentsArgsIface {
  orgId: string;
  ticketMedium: string;
  level: number;
  daysBack: number;
  sampleLimit: number;
  minClusterFraction: number;
  maxChildrenPerNode: number;
}
