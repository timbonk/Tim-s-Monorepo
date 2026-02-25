import { z } from 'zod';

export interface ValidateMembershipArgsIface {
  userId: string;
  orgId: string;
  teamId: string;
}

export const ValidateMembershipResponseSchema = z.object({
  is_member: z.boolean(),
});

export type ValidateMembershipResponseIface = z.infer<typeof ValidateMembershipResponseSchema>;
