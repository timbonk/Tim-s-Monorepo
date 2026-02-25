export const CHART_COLORS = {
  primary: 'var(--theme-purple-600)', // Primary color

  // Purples (Veronica) - More contrast
  purple: [
    'var(--theme-purple-600)', // 600 - Primary (deep)
    'var(--theme-purple-500)', // 500 - Vibrant
    'var(--theme-purple-400)', // 400 - Softer
    'var(--theme-purple-200)', // 300 - Light accent
  ],

  // Teals (Non Photo Blue) - Balanced contrast
  teal: [
    'var(--chart-teal-600)', // 600 - Main tone
    'var(--chart-teal-500)', // 500 - Vibrant
    'var(--chart-teal-400)', // 400 - Softer contrast
    'var(--chart-teal-300)', // 300 - Light pastel
  ],

  // Reds (Bittersweet) - Stronger contrast
  red: [
    'var(--chart-red-600)', // 600 - Main tone
    'var(--chart-red-500)', // 500 - Vibrant
    'var(--chart-red-400)', // 400 - Softer coral
    'var(--chart-red-300)', // 300 - Light pastel
  ],

  // Golds (Amber) - Warmer contrast
  gold: [
    'var(--chart-gold-600)', // 600 - Main tone
    'var(--chart-gold-500)', // 500 - Vibrant gold
    'var(--chart-gold-400)', // 400 - Softer warm
    'var(--chart-gold-300)', // 300 - Light pastel
  ],

  // Blues (Cornflower) - Less blending
  blue: [
    'var(--chart-blue-600)', // 600 - Main tone
    'var(--chart-blue-500)', // 500 - Vibrant
    'var(--chart-blue-400)', // 400 - Softer sky blue
    'var(--chart-blue-300)', // 300 - Light pastel
  ],

  // Neutral Grays - For better contrast when needed
  gray: [
    'var(--chart-gray-600)', // 600 - Mid gray
    'var(--chart-gray-500)', // 500 - Balanced
    'var(--chart-gray-400)', // 400 - Soft gray
    'var(--chart-gray-300)', // 300 - Very light
  ],

  // **Extended multichromatic palette** (for charts with >7 variables)
  multichromatic: [
    'var(--theme-purple-600)',
    'var(--theme-purple-500)',
    'var(--theme-purple-400)',
    'var(--theme-purple-200)',
    'var(--chart-teal-600)',
    'var(--chart-teal-500)',
    'var(--chart-teal-400)',
    'var(--chart-teal-300)',
    'var(--chart-red-600)',
    'var(--chart-red-500)',
    'var(--chart-red-400)',
    'var(--chart-red-300)',
    'var(--chart-gold-600)',
    'var(--chart-gold-500)',
    'var(--chart-gold-400)',
    'var(--chart-gold-300)',
    'var(--chart-blue-600)',
    'var(--chart-blue-500)',
    'var(--chart-blue-400)',
    'var(--chart-blue-300)',
    'var(--chart-gray-600)',
    'var(--chart-gray-500)',
    'var(--chart-gray-400)',
    'var(--chart-gray-300)',
  ],
} as const;

export const getChartColor = (index: number, mode: 'grouped' | 'multi' = 'multi'): string => {
  if (mode === 'grouped') {
    // Cycle through color families for nested groups
    const families = [
      CHART_COLORS.purple,
      CHART_COLORS.teal,
      CHART_COLORS.red,
      CHART_COLORS.gold,
      CHART_COLORS.blue,
      CHART_COLORS.gray,
    ];
    const groupIndex = index % families.length;
    return families[groupIndex][index % families[groupIndex].length];
  }

  // Multichromatic mode for large datasets
  return CHART_COLORS.multichromatic[index % CHART_COLORS.multichromatic.length];
};
