'use client';

import { useState } from 'react';
import { Target, ChevronDown, ChevronUp } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { motion, AnimatePresence } from 'framer-motion';

interface ScenarioInjectionMessageProps {
  scenario_ids: string[];
  turn_index: number;
}

export const ScenarioInjectionMessage = ({
  scenario_ids,
  turn_index,
}: ScenarioInjectionMessageProps) => {
  const [isCollapsed, setIsCollapsed] = useState(true);

  if (!scenario_ids || scenario_ids.length === 0) {
    return null;
  }

  return (
    <div className="flex justify-start w-full max-w-[80%]">
      <div className="w-full">
        <div className="rounded-lg py-2 px-3 my-2 bg-purple-50 dark:bg-purple-900/40 border border-purple-200 dark:border-purple-700/30 text-primary w-full">
          <div
            className="flex items-center justify-between text-purple-700 dark:text-purple-300 text-sm cursor-pointer hover:text-purple-800 dark:hover:text-purple-100 transition-colors"
            onClick={() => setIsCollapsed(!isCollapsed)}
          >
            <div className="flex items-center gap-2">
              <Target className="w-4 h-4" />
              <span className="font-medium">Scenario Injected (Turn {turn_index})</span>
              <span className="text-xs text-purple-700 dark:text-purple-300">
                ({scenario_ids.length} {scenario_ids.length === 1 ? 'scenario' : 'scenarios'})
              </span>
            </div>
            <div className="text-purple-700 dark:text-purple-300">
              {isCollapsed ? (
                <ChevronDown className="w-4 h-4" />
              ) : (
                <ChevronUp className="w-4 h-4" />
              )}
            </div>
          </div>

          <AnimatePresence initial={false}>
            {!isCollapsed && (
              <motion.div
                initial={{ height: 0, opacity: 0 }}
                animate={{ height: 'auto', opacity: 1 }}
                exit={{ height: 0, opacity: 0 }}
                transition={{ duration: 0.2 }}
                className="overflow-hidden"
              >
                <div className="mt-3 flex flex-wrap gap-2">
                  {scenario_ids.map((id, idx) => (
                    <Badge
                      key={idx}
                      variant="outline"
                      className="bg-purple-100 dark:bg-purple-800/40 border border-purple-200 dark:border-purple-600/30 text-purple-700 dark:text-purple-300"
                    >
                      {id}
                    </Badge>
                  ))}
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </div>
  );
};
