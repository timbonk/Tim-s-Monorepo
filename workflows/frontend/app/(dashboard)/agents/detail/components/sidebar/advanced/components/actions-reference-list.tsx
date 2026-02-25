import { APIMethodChip } from '@/components/chips/APIMethodChip';
import { BodySmall } from '@/components/typography/brand';
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from '@/components/ui/accordion';
import { selectedAgentAtom } from '@/jotai/agents';
import { useAtomValue } from 'jotai';

export const ActionsReferenceList = () => {
  const selectedAgent = useAtomValue(selectedAgentAtom);
  const hasActions = selectedAgent?.actions && selectedAgent.actions.length > 0;

  return (
    <div className="h-full w-full overflow-auto">
      {hasActions ? (
        <Accordion type="multiple" className="w-full">
          {selectedAgent.actions.map((action, idx) => (
            <AccordionItem value={action.id} key={action.id}>
              <AccordionTrigger className="pr-4 py-2 hover:bg-muted/50">
                <div className="flex items-center gap-2">
                  <div>
                    <APIMethodChip method={action.method} />
                  </div>
                  <div className="flex flex-col items-start">
                    <BodySmall>{action.name}</BodySmall>
                  </div>
                </div>
              </AccordionTrigger>
              <AccordionContent className="px-4">
                <div className="mt-2">
                  <BodySmall className="mb-1">Input Schema:</BodySmall>
                  <pre className="p-2 rounded-md text-xs text-secondary overflow-auto">
                    {JSON.stringify(action.input_schema, null, 2)}
                  </pre>
                </div>
                {action.description && (
                  <div className="mt-3">
                    <BodySmall className="mb-1">Description:</BodySmall>
                    <BodySmall isSecondary={true}>{action.description}</BodySmall>
                  </div>
                )}
              </AccordionContent>
            </AccordionItem>
          ))}
        </Accordion>
      ) : (
        <div className="flex flex-col items-center justify-center h-full text-muted-foreground">
          <p>No actions available</p>
        </div>
      )}
    </div>
  );
};
