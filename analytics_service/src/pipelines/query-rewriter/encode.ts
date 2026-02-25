// WORKAROUND: Lucene grammar treats colons as field separators, breaking URLs.
// Encode before parsing, decode after extracting term values.
// TODO: Consider fixing the grammar or requiring quoted URLs instead.

const LITERAL_BACKSLASH = 'LITERAL_BACKSLASH_PLACEHOLDER';
const HTTP_COLON = 'HTTP_COLON_PLACEHOLDER';
const HTTPS_COLON = 'HTTPS_COLON_PLACEHOLDER';
const LOCALHOST_COLON = 'LOCALHOST_COLON_PLACEHOLDER';

export const encodeSpecialTokens = (query: string): string => {
  return query
    .replace(/\\\\/g, LITERAL_BACKSLASH)
    .replace(/http:\/\//g, `http${HTTP_COLON}//`)
    .replace(/https:\/\//g, `https${HTTPS_COLON}//`)
    .replace(/localhost:(\d{1,5})/g, `localhost${LOCALHOST_COLON}$1`);
};

export const decodeSpecialTokens = (term: string): string => {
  return term
    .replace(new RegExp(LITERAL_BACKSLASH, 'g'), '\\')
    .replace(new RegExp(`http${HTTP_COLON}//`, 'g'), 'http://')
    .replace(new RegExp(`https${HTTPS_COLON}//`, 'g'), 'https://')
    .replace(new RegExp(`localhost${LOCALHOST_COLON}(\\d{1,5})`, 'g'), 'localhost:$1');
};
