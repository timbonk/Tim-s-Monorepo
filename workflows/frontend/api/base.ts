import { API_PREFIX } from '@/config';
import { getAuthHeaders } from '@/lib/api-headers';
const TIME_OUT = 10000;

const baseOptions = {
  method: 'GET',
  headers: {
    'Content-Type': 'application/json',
  },
};

const baseFetch = async <T>(
  url: string,
  accessToken?: string,
  options: RequestInit = {},
): Promise<T> => {
  const finalOptions = {
    ...baseOptions,
    ...options,
    headers: {
      ...baseOptions.headers,
      ...(accessToken ? getAuthHeaders({ accessToken: accessToken }) : {}),
      ...options.headers,
    },
  };

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), TIME_OUT);
  finalOptions.signal = controller.signal;

  if (url.startsWith('/')) {
    url = API_PREFIX + url;
  }

  try {
    const response = await fetch(url, finalOptions);
    clearTimeout(timeoutId);

    if (!response.ok) {
      const errorData = await response.json();
      throw errorData;
    }

    return response.json() as Promise<T>;
  } catch (error) {
    clearTimeout(timeoutId);
    throw error;
  }
};

export const get = <T>(
  url: string,
  options: RequestInit = {},
  accessToken?: string,
): Promise<T> => {
  return baseFetch<T>(url, accessToken, { ...options, method: 'GET' });
};

export const post = <T>(
  url: string,
  body: any,
  options: RequestInit = {},
  accessToken?: string,
) => {
  return baseFetch<T>(url, accessToken, {
    ...options,
    method: 'POST',
    body: JSON.stringify(body),
  });
};

export const deleteRequest = <T>(url: string, options: RequestInit = {}, accessToken?: string) => {
  return baseFetch<T>(url, accessToken, { ...options, method: 'DELETE' });
};

export const put = <T>(url: string, body: any, options: RequestInit = {}, accessToken?: string) => {
  return baseFetch<T>(url, accessToken, {
    ...options,
    method: 'PUT',
    body: JSON.stringify(body),
  });
};

export type CommonResponse = {
  policy_id: any;
  result: 'success' | 'fail';
};

// Usage
// import { get, post } from './simpleFetch';
// get('/api/data', {}, 'your-access-token').then(data => console.log(data)).catch(err => console.error(err));
