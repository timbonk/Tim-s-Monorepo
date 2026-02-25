import { toast } from 'sonner';

export const handleCopyText = (text: string | undefined, message?: string) => {
  if (!text) {
    toast.error('Unable to copy');
    return;
  }

  navigator.clipboard.writeText(text);
  toast.success(message ? message + ' copied to clipboard' : 'Copied to clipboard');
};
