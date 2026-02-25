import { DiffSection, AgentDetailFiles, AgentDetailFolders } from '@/app/(dashboard)/agents/types';
import { NonTechnicalDifferenceView } from '@/components/non-technical-difference-view';
import { BodySmall, Heading6 } from '@/components/typography/brand';
import { activeFileAtom } from '@/jotai/agents';
import { useAtom } from 'jotai';
import { Pencil, ChevronDown, ChevronRight } from 'lucide-react';
import { useRouter } from 'next/navigation';

interface SectionDiffProps extends DiffSection {
  index: number;
  isExpanded: boolean;
  onToggle: (sectionKey: string) => void;
  sectionKey: string;
}

export const SectionDiff = ({
  index,
  isExpanded,
  onToggle,
  sectionKey,
  ...section
}: SectionDiffProps) => {
  const [, setActiveFile] = useAtom(activeFileAtom);
  const router = useRouter();

  const hasChanges = section.original !== section.modified;

  // Don't render if there are no changes
  if (!hasChanges) {
    return null;
  }

  const handleNavigate = () => {
    setActiveFile({
      folder: section.folder,
      file: section.file,
      section: section?.section || '',
    });

    // Update the URL - clean conflicting params to avoid pollution
    const params = new URLSearchParams(window.location.search);
    if (
      section.folder === AgentDetailFolders.DEV_MODE &&
      section.file === AgentDetailFiles.SYSTEM_PROMPT
    ) {
      params.set('section', 'dev_mode_system_prompt');
      params.delete('file');
    } else {
      params.set('file', section.file);
      params.delete('section');
    }
    router.push(`?${params.toString()}`, { scroll: false });

    window.dispatchEvent(
      new CustomEvent('fileSelected', {
        detail: {
          folder: section.folder,
          fileName: section.file,
          fileType: 'component',
        },
      }),
    );
  };

  return (
    <div className={isExpanded ? 'mb-6' : 'mb-3'}>
      <div className="mb-2">
        <div className="flex gap-2 items-center">
          <button
            onClick={() => onToggle(sectionKey)}
            className="flex items-center justify-center w-4 h-4 text-secondary hover:text-primary transition-colors"
          >
            {isExpanded ? (
              <ChevronDown className="w-3 h-3" />
            ) : (
              <ChevronRight className="w-3 h-3" />
            )}
          </button>
          <Heading6 className="flex justify-between items-center">{section.title}</Heading6>
          {section.title !== 'Voice Configuration' && (
            <Pencil
              className="w-3 h-3 text-secondary hover:text-primary hover:cursor-pointer"
              onClick={handleNavigate}
            />
          )}
        </div>

        {isExpanded && section.description && (
          <BodySmall isSecondary={true} className="mt-1">
            {section.description}
          </BodySmall>
        )}
      </div>
      {isExpanded && (
        <NonTechnicalDifferenceView original={section.original} modified={section.modified} />
      )}
    </div>
  );
};
