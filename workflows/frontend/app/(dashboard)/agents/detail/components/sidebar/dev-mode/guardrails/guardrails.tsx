'use client';

import { pluralize } from '../../../../../utils';
import { AddGuardrailButton } from './components/create-guardrail-modal';
import { GuardrailList } from './components/guardrail-list';
import { GuardrailHandleMethod } from '@/app/(dashboard)/agents/types';
import { APP_ROUTES } from '@/app/routes';
import { TextContainer } from '@/components/containers/TextContainer';
import { Heading5 } from '@/components/typography/brand';
import { selectedAgentAtom } from '@/jotai/agents';
import { useAtom } from 'jotai';
import { AlertTriangle } from 'lucide-react';
import { useRouter } from 'next/navigation';
import * as React from 'react';

// Quick stats component
const QuickStats = ({
  guardrailCount,
  activeCount,
}: {
  guardrailCount: number;
  activeCount: number;
}) => {
  return (
    <div className="grid grid-cols-2 gap-3 mb-4">
      <div className="p-3 rounded-lg bg-background-secondary border border-border">
        <div className="text-lg font-semibold">{guardrailCount}</div>
        <div className="text-xs text-secondary">Total guardrails</div>
      </div>
      <div className="p-3 rounded-lg bg-background-secondary border border-border">
        <div className="text-lg font-semibold">{activeCount}</div>
        <div className="text-xs text-secondary">Active guardrails</div>
      </div>
    </div>
  );
};

// Guardrails list header
const GuardrailsListHeader = () => {
  return (
    <div className="flex justify-between items-center gap-2 mb-3">
      <div className="flex items-center gap-2">
        <span className="text-sm font-medium">Your guardrails</span>
      </div>
      <AddGuardrailButton />
    </div>
  );
};

const Guardrails = () => {
  const router = useRouter();
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);

  if (!selectedAgent) {
    router.push(APP_ROUTES.AGENTS.ROOT);
    return null;
  }

  function handleMethodChange(guardrailId: string, method: GuardrailHandleMethod) {
    if (!selectedAgent) return;

    const updatedGuardrails = selectedAgent?.guardrails?.map((guardrail) =>
      guardrail.id === guardrailId ? { ...guardrail, handle_method: method } : guardrail,
    );

    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        guardrails: updatedGuardrails,
      };
    });
  }

  function handleDeleteGuardrail(guardrailId: string) {
    if (!selectedAgent) return;

    const updatedGuardrails = selectedAgent?.guardrails?.filter(
      (guardrail) => guardrail.id !== guardrailId,
    );

    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        guardrails: updatedGuardrails,
      };
    });
  }

  function handleToggleActive(guardrailId: string) {
    if (!selectedAgent) return;

    const updatedGuardrails = selectedAgent?.guardrails?.map((guardrail) =>
      guardrail.id === guardrailId ? { ...guardrail, enabled: !guardrail.enabled } : guardrail,
    );

    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        guardrails: updatedGuardrails,
      };
    });
  }

  return (
    <TextContainer variant="heading-5" isForm={true}>
      <Heading5
        subheader={`${selectedAgent?.guardrails?.length} ${pluralize(
          selectedAgent?.guardrails?.length,
          'active guardrail',
        )}`}
        isBorder={true}
      >
        Guardrails overview
      </Heading5>
      <QuickStats
        guardrailCount={selectedAgent?.guardrails?.length}
        activeCount={selectedAgent?.guardrails?.filter((g) => g.enabled).length}
      />

      <div className="space-y-3">
        <GuardrailsListHeader />
        {/* No guardrails configured yet */}
        {selectedAgent?.guardrails?.length === 0 && (
          <div className="p-3 rounded-lg bg-background-secondary border border-border flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-amber-600 dark:text-amber-400" />
            <span className="text-sm text-secondary">No guardrails configured yet</span>
          </div>
        )}

        {/* Guardrails configured */}
        {selectedAgent?.guardrails?.length > 0 && (
          <GuardrailList
            guardrails={selectedAgent?.guardrails}
            onHandleMethodChange={handleMethodChange}
            onToggleActive={handleToggleActive}
            onDelete={handleDeleteGuardrail}
          />
        )}
      </div>
    </TextContainer>
  );
};

export default Guardrails;
