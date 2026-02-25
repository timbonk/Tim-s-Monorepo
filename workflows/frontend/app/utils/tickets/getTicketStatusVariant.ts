export const getTicketStatusVariant = (status: string) => {
  if (['resolved', 'approved', 'closed', 'started'].includes(status)) {
    return 'success';
  }
  if (['in_process', 'user_ended', 'transferred'].includes(status)) {
    return 'info';
  }
  if (['pending', 'processing'].includes(status)) {
    return 'warning';
  }
  if (['rejected'].includes(status)) {
    return 'destructive';
  }
  return 'default';
};
