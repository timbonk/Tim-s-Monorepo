import { CountryCodes } from './types';

export const COUNTRY_CODES = [
  { code: CountryCodes.US, name: 'United States' },
  { code: CountryCodes.CA, name: 'Canada' },
  { code: CountryCodes.UK, name: 'United Kingdom' },
  // { code: "IN", name: "India" },
  // { code: "NG", name: "Nigeria" },
  // { code: "ZA", name: "South Africa" },
  // { code: "KE", name: "Kenya" },
  // { code: "TZ", name: "Tanzania" },
  // { code: "UG", name: "Uganda" },
  // { code: "GH", name: "Ghana" },
  // { code: "ET", name: "Ethiopia" },
] as const;

export const CITIES = [
  // United States
  { name: 'New York', code: 'US' },
  { name: 'Los Angeles', code: 'US' },
  { name: 'Chicago', code: 'US' },
  { name: 'Houston', code: 'US' },
  // Canada
  { name: 'Toronto', code: 'CA' },
  // United Kingdom
  { name: 'London', code: 'GB' },
  { name: 'Manchester', code: 'GB' },
  { name: 'Birmingham', code: 'GB' },
  // // India
  // { name: "Mumbai", code: "IN" },
  // { name: "Delhi", code: "IN" },
  // { name: "Bangalore", code: "IN" },
  // // Nigeria
  // { name: "Lagos", code: "NG" },
  // { name: "Abuja", code: "NG" },
  // { name: "Port Harcourt", code: "NG" },
  // // South Africa
  // { name: "Johannesburg", code: "ZA" },
  // { name: "Cape Town", code: "ZA" },
  // { name: "Durban", code: "ZA" },
  // // Kenya
  // { name: "Nairobi", code: "KE" },
  // { name: "Mombasa", code: "KE" },
  // // Tanzania
  // { name: "Dar es Salaam", code: "TZ" },
  // { name: "Zanzibar", code: "TZ" },
  // // Uganda
  // { name: "Kampala", code: "UG" },
  // { name: "Entebbe", code: "UG" },
  // // Ghana
  // { name: "Accra", code: "GH" },
  // { name: "Kumasi", code: "GH" },
  // // Ethiopia
  // { name: "Addis Ababa", code: "ET" },
  // { name: "Dire Dawa", code: "ET" },
] as const;

export const DEFAULT_INITIALIZATION_VALUES_HEADER = 'Default initialization values (optional)';

export const DEFAULT_INITIALIZATION_VALUES_DESCRIPTION =
  'Default initialization values will be passed to any agent attached to this phone number and can be overwritten.';
