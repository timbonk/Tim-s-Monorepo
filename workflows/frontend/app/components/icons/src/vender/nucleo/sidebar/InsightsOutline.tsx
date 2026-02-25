// GENERATE BY script
// DON NOT EDIT IT MANUALLY

import * as React from 'react';
import data from './InsightsOutline.json';
import IconBase from '@/app/components/icons/IconBase';
import type { IconBaseProps, IconData } from '@/app/components/icons/IconBase';

const Icon = React.forwardRef<React.MutableRefObject<SVGElement>, Omit<IconBaseProps, 'data'>>(
  (props, ref) => <IconBase {...props} ref={ref} data={data as unknown as IconData} />,
);

Icon.displayName = 'InsightsOutline';

export default Icon;
