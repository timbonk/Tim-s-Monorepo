import ScrollTextIcon from '@/app/components/icons/nucleo/outline/scroll-text';
import FilesIcon from '@/app/components/icons/nucleo/outline/files';
import GridLayoutIcon from '@/app/components/icons/nucleo/outline/grid-layout';
import DatabaseIcon from '@/app/components/icons/nucleo/outline/database';
import UserSettingsIcon from '@/app/components/icons/nucleo/outline/user-settings';
import ClipboardCheckIcon from '@/app/components/icons/nucleo/outline/clipboard-check';
import TerminalIcon from '@/app/components/icons/nucleo/outline/terminal';

export const sidebarFolderIconsList = [
  {
    name: 'Policies',
    description: 'Templates for system prompts',
    icon: ScrollTextIcon,
    fgColor: '#8B5CF6', // Violet-500 - vibrant purple
    bgColor: 'rgba(139, 92, 246, 0.2)',
  },
  {
    name: 'General_Information',
    description: 'General data and information',
    icon: FilesIcon,
    fgColor: '#F97316', // Orange-500 - warm accent
    bgColor: 'rgba(249, 115, 22, 0.2)',
  },
  {
    name: 'Scenarios',
    description: 'Specific training scenarios',
    icon: GridLayoutIcon,
    fgColor: '#3B82F6', // Blue-500 - classic blue
    bgColor: 'rgba(59, 130, 246, 0.2)',
  },
  {
    name: 'Data_Sources',
    description: 'Documents and APIs',
    icon: DatabaseIcon,
    fgColor: '#14B8A6', // Teal-500 - vibrant teal
    bgColor: 'rgba(20, 184, 166, 0.2)',
  },
  {
    name: 'Personalization',
    description: 'Agent identities and config',
    icon: UserSettingsIcon,
    fgColor: '#EC4899', // Pink-500 - vibrant pink
    bgColor: 'rgba(236, 72, 153, 0.2)',
  },
  {
    name: 'Evaluation',
    description: 'Agent evaluation',
    icon: ClipboardCheckIcon,
    fgColor: '#22C55E', // Green-500 - vibrant green
    bgColor: 'rgba(34, 197, 94, 0.2)',
  },
  {
    name: 'Advanced',
    description: 'Engineering and other advanced functionality',
    icon: TerminalIcon,
    fgColor: '#EAB308', // Yellow-500 - golden yellow
    bgColor: 'rgba(234, 179, 8, 0.2)',
  },
];
