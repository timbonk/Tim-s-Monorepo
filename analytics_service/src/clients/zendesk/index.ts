import * as oauth from './oauth.js';
import * as tickets from './tickets.js';

// -- Re-exports --

export const exchangeCodeForToken = oauth.exchangeCodeForToken;
export const verifyToken = oauth.verifyToken;
export const listTickets = tickets.listTickets;
export const getTicketComments = tickets.getTicketComments;

// -- Type re-exports --

export type { oauth, tickets };
