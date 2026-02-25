import { SharedCodeKind, PublishStatus } from './types';

/**
 * Display labels for code kinds
 */
export const CODE_KIND_LABELS: Record<SharedCodeKind, string> = {
  [SharedCodeKind.POST_CONVERSATION]: 'Post Conversation',
  [SharedCodeKind.EXECUTABLE_BLOCK]: 'Executable Block',
};

/**
 * Display labels for publish status
 */
export const PUBLISH_STATUS_LABELS: Record<PublishStatus, string> = {
  [PublishStatus.DRAFT]: 'Draft',
  [PublishStatus.PUBLISHED]: 'Published',
  [PublishStatus.ARCHIVED]: 'Archived',
};
