import { cn } from '@/lib/utils';

interface StatusCodeProps {
  code: number;
}

export const StatusCode = ({ code }: StatusCodeProps) => {
  const getStatusCodeColor = (code: number) => {
    if (code >= 200 && code < 300) return 'bg-green-100 text-green-800';
    if (code >= 300 && code < 400) return 'bg-blue-100 text-blue-800';
    if (code >= 400 && code < 500) return 'bg-brand-100 text-brand-800';
    if (code >= 500) return 'bg-red-100 text-red-800';
    return 'bg-background text-gray-800';
  };

  const getStatusText = (code: number) => {
    const statusTexts: Record<number, string> = {
      200: 'OK',
      201: 'Created',
      204: 'No Content',
      400: 'Bad Request',
      401: 'Unauthorized',
      403: 'Forbidden',
      404: 'Not Found',
      500: 'Internal Server Error',
      502: 'Bad Gateway',
      503: 'Service Unavailable',
    };
    return statusTexts[code] || '';
  };

  return (
    <span className={cn('px-2 py-1 rounded-md font-medium', getStatusCodeColor(code))}>
      {code} {getStatusText(code)}
    </span>
  );
};
