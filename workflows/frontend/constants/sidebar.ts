/**
 * Sidebar dimension constants
 * Used across layout, tester sidebar, and floating widgets
 */

// Tester sidebar is resizable (similar to Atlas)
export const TESTER_SIDEBAR_MIN_WIDTH = 320;
export const TESTER_SIDEBAR_DEFAULT_WIDTH = 420;
export const TESTER_SIDEBAR_MAX_WIDTH = 800;

// Atlas sidebar is resizable, but these are default/min/max bounds
export const ATLAS_SIDEBAR_MIN_WIDTH = 300;
export const ATLAS_SIDEBAR_DEFAULT_WIDTH = 420;
export const ATLAS_SIDEBAR_MAX_WIDTH = 800;

// Animation spring config for sidebar animations
export const SIDEBAR_SPRING_CONFIG = {
  type: 'spring' as const,
  stiffness: 400,
  damping: 35,
};
