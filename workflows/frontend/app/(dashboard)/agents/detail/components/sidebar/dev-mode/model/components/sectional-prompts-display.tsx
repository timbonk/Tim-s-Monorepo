'use client';

import { SystemPromptConfig } from '@/app/(dashboard)/agents/types';
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from '@/components/ui/accordion';

// Component to display sectional prompts when DPI is enabled
export const SectionalPromptsDisplay = ({ config }: { config: SystemPromptConfig }) => {
  // Check if we have any content to display
  const hasBasePrompt =
    config.base_prompt || (config.always_on_tools && config.always_on_tools.length > 0);
  const hasScenarios = config.scenarios && config.scenarios.length > 0;
  const hasAnyContent = hasBasePrompt || hasScenarios;

  return (
    <div className="space-y-6">
      {/* Base Prompt Section - only render if we have content */}
      {hasBasePrompt && (
        <div className="space-y-3">
          <h3 className="text-lg font-semibold text-foreground">Base Prompt</h3>
          <Accordion type="single" collapsible className="w-full">
            <AccordionItem value="base-prompt">
              <AccordionTrigger className="pr-4 py-2 hover:bg-muted/50">
                <span className="font-medium text-foreground">View base prompt</span>
              </AccordionTrigger>
              <AccordionContent className="px-4">
                <div className="space-y-4">
                  {config.base_prompt && (
                    <div className="bg-muted/50 rounded-lg p-4 border">
                      <pre className="whitespace-pre-wrap text-sm text-foreground font-mono">
                        {config.base_prompt}
                      </pre>
                    </div>
                  )}

                  {config.always_on_tools && config.always_on_tools.length > 0 && (
                    <div>
                      <h5 className="text-sm font-semibold text-foreground mb-2">
                        Always-On Tools
                      </h5>
                      <div className="flex flex-wrap gap-2">
                        {config.always_on_tools.map((tool, index) => (
                          <span
                            key={index}
                            className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-200"
                          >
                            {tool}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </AccordionContent>
            </AccordionItem>
          </Accordion>
        </div>
      )}

      {/* Scenario Prompts Section - only render if we have scenarios */}
      {hasScenarios && (
        <div className="space-y-3">
          <h3 className="text-lg font-semibold text-foreground">Scenario prompts</h3>
          <Accordion type="multiple" className="w-full">
            {config.scenarios.map((scenario) => (
              <AccordionItem value={scenario.id} key={scenario.id}>
                <AccordionTrigger className="pr-4 py-2 hover:bg-muted/50">
                  <span className="font-medium text-foreground">{scenario.name}</span>
                </AccordionTrigger>
                <AccordionContent className="px-4">
                  <div className="space-y-4">
                    {scenario.summary && (
                      <div>
                        <h5 className="text-sm font-semibold text-foreground mb-2">Summary</h5>
                        <div className="bg-muted/20 rounded p-3 border-l-4 border-green-500">
                          <p className="text-sm text-foreground">{scenario.summary}</p>
                        </div>
                      </div>
                    )}

                    {scenario.scenario_prompt && (
                      <div className="bg-muted/50 rounded-lg p-4 border">
                        <pre className="whitespace-pre-wrap text-sm text-foreground font-mono">
                          {scenario.scenario_prompt}
                        </pre>
                      </div>
                    )}

                    {scenario.allowed_tools && scenario.allowed_tools.length > 0 && (
                      <div>
                        <h5 className="text-sm font-semibold text-foreground mb-2">
                          Allowed Tools
                        </h5>
                        <div className="flex flex-wrap gap-2">
                          {scenario.allowed_tools.map((tool, index) => (
                            <span
                              key={index}
                              className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-200"
                            >
                              {tool}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                </AccordionContent>
              </AccordionItem>
            ))}
          </Accordion>
        </div>
      )}

      {/* Empty State - only show when no content exists */}
      {!hasAnyContent && (
        <div className="text-center py-8 text-muted-foreground">
          <p>No sectional prompt configuration found.</p>
          <p className="text-sm mt-1">Configure your scenarios to see them here.</p>
        </div>
      )}
    </div>
  );
};
