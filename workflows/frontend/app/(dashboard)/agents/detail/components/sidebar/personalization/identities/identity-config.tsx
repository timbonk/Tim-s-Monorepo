'use client';

import { IdentityEditor } from './identity-editor';
import {
  Identity,
  IdentityConfig,
  RoutingStrategy,
  Gender,
  VoiceProvider,
  VoiceName,
  VoiceId,
  VoiceSpeed,
} from '@/app/(dashboard)/agents/types';
import { Card } from '@/components/ui/card';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Slider } from '@/components/ui/slider';
import { useEffect } from 'react';
import { isDevModeAtom, selectedAgentAtom } from '@/jotai/agents';
import { useAtom, useAtomValue } from 'jotai';
import { TextContainer } from '@/components/containers/TextContainer';
import { BodySmall, Heading5, Heading6 } from '@/components/typography/brand';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

export const IdentityConfigEditor = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  const isDevMode = useAtomValue(isDevModeAtom);

  useEffect(() => {
    if (!selectedAgent) return;

    const config = selectedAgent.identity_config || {
      strategy: RoutingStrategy.RANDOM,
      identities: [
        {
          agent_name: selectedAgent?.name || '',
        },
      ],
    };

    if (
      config.strategy === RoutingStrategy.RANDOM &&
      (!config.probabilities ||
        Object.keys(config.probabilities).length !== config.identities.length)
    ) {
      const initialProbabilities: Record<number, number> = {};
      const equalProb = 1 / config.identities.length;
      config.identities.forEach((_, index) => {
        initialProbabilities[index] = equalProb;
      });
      setSelectedAgent((prevState) => {
        if (!prevState) return prevState;
        return {
          ...prevState,
          identity_config: { ...config, probabilities: initialProbabilities },
        };
      });
    }
  }, [selectedAgent, setSelectedAgent]);

  if (!selectedAgent) return null;

  const config = selectedAgent.identity_config || {
    strategy: RoutingStrategy.RANDOM,
    identities: [
      {
        agent_name: selectedAgent?.name || '',
      },
    ],
  };

  const onChange = (newConfig: IdentityConfig) => {
    setSelectedAgent((prevState) => {
      if (!prevState) return prevState;
      return {
        ...prevState,
        identity_config: newConfig,
      };
    });
  };

  const handleIdentityUpdate = (index: number, identity: Identity) => {
    const newIdentities = [...config.identities];
    newIdentities[index] = identity;
    onChange({ ...config, identities: newIdentities });
  };

  // Handles changes to probability sliders
  // When a slider moves, it only affects one other slider (the next non-zero one)
  // This creates a predictable "cascade" effect when adjusting probabilities
  const handleProbabilityChange = (index: number, value: number[]) => {
    const newValue = value[0] / 100; // Convert from percentage to decimal
    if (config.identities.length === 1) {
      onChange({ ...config, probabilities: { [index]: 1 } });
      return;
    }

    const newProbabilities: Record<number, number> = { ...config.probabilities };
    const oldValue = newProbabilities[index] || 0;
    const valueDiff = newValue - oldValue;

    // Set the new value for the slider being moved
    newProbabilities[index] = newValue;

    // Find the next non-zero slider to adjust (wrapping around to index 0 if needed)
    // This ensures we only affect one other slider and maintains 100% total
    let nextIndex = (index + 1) % config.identities.length;
    while (nextIndex !== index && (newProbabilities[nextIndex] || 0) <= 0 && valueDiff > 0) {
      nextIndex = (nextIndex + 1) % config.identities.length;
    }

    // If we couldn't find a non-zero slider after our index, start from the beginning
    if (nextIndex === index) {
      nextIndex = 0;
      while (nextIndex === index || (newProbabilities[nextIndex] || 0) <= 0) {
        nextIndex++;
        if (nextIndex >= config.identities.length) {
          return; // No available sliders to adjust
        }
      }
    }

    // Adjust the next slider by the opposite amount to maintain 100% total
    const nextValue = (newProbabilities[nextIndex] || 0) - valueDiff;
    if (nextValue < 0) {
      // If next slider would go negative, cap both values
      const available = newProbabilities[nextIndex] || 0;
      newProbabilities[index] = oldValue + available;
      newProbabilities[nextIndex] = 0;
    } else {
      newProbabilities[nextIndex] = nextValue;
    }

    onChange({ ...config, probabilities: newProbabilities });
  };

  // When an identity is deleted, its probability is given to the next identity
  const handleIdentityDelete = (index: number) => {
    const newIdentities = config.identities.filter((_, i) => i !== index);

    if (config.strategy === RoutingStrategy.RANDOM && config.probabilities) {
      const deletedProb = config.probabilities[index] || 0;
      const newProbabilities: Record<number, number> = {};

      // Find next identity to receive the deleted probability
      let nextIndex = (index + 1) % config.identities.length;
      while (nextIndex === index) {
        nextIndex = (nextIndex + 1) % config.identities.length;
      }

      // Rebuild probabilities with adjusted indices
      Object.entries(config.probabilities).forEach(([key, value]) => {
        const numKey = Number(key);
        if (numKey !== index) {
          const newKey = numKey > index ? numKey - 1 : numKey;
          if (numKey === nextIndex) {
            // Add deleted probability to next identity
            newProbabilities[newKey] = value + deletedProb;
          } else {
            newProbabilities[newKey] = value;
          }
        }
      });

      onChange({
        ...config,
        identities: newIdentities,
        probabilities: newProbabilities,
      });
    } else {
      onChange({ ...config, identities: newIdentities });
    }
  };

  const handleAddIdentity = () => {
    onChange({
      ...config,
      identities: [
        ...config.identities,
        {
          agent_name: VoiceName.MARISSA,
          gender: Gender.FEMALE,
          voice_model: null,
          voice_settings: {
            voice_provider: VoiceProvider.ELEVENLABS,
            voice_id: VoiceId.MARISSA,
            voice_speed: VoiceSpeed.MARISSA,
            voice_name: VoiceName.MARISSA,
          },
          timezone: 'America/Los_Angeles',
        },
      ],
    });
  };

  const renderDistributionSection = () => (
    <TextContainer variant="heading-6" isForm={true}>
      <Heading6
        subheader={'Calls will be assigned to your identities based on the frequency provided.'}
      >
        Frequency distribution
      </Heading6>
      {config.strategy === RoutingStrategy.RANDOM && (
        <div className="space-y-2">
          <div className="space-y-4">
            {config.identities.map((identity, index) => (
              <div key={index} className="space-y-2">
                <div className="flex justify-between items-center">
                  <BodySmall>
                    Identity {index + 1}
                    {identity.agent_name ? ` : ${identity.agent_name}` : ''}
                  </BodySmall>
                  <BodySmall>{((config.probabilities?.[index] || 0) * 100).toFixed(1)}%</BodySmall>
                </div>
                <div className={config.identities.length === 1 ? 'opacity-50' : ''}>
                  <Slider
                    value={[Math.round((config.probabilities?.[index] || 0) * 100)]}
                    max={100}
                    step={1}
                    disabled={config.identities.length === 1 || isAgentDisabled}
                    onValueChange={(value) => handleProbabilityChange(index, value)}
                    className={config.identities.length > 1 ? 'cursor-pointer' : ''}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {config.strategy === RoutingStrategy.CUSTOM && (
        <Card className="p-4 mt-6">
          <Label>Custom Routing Code</Label>
          <Textarea
            value={config.custom_code || ''}
            onChange={(e) => onChange({ ...config, custom_code: e.target.value })}
            placeholder="Enter Python code for custom routing logic"
            className="mt-2"
            rows={6}
            disabled={isAgentDisabled}
          />
        </Card>
      )}
    </TextContainer>
  );

  const renderIdentitiesSection = () => (
    <TextContainer variant="heading-6" isForm={true}>
      <Heading6 subheader={'Each identity created will only be associated with this agent.'}>
        Identities
      </Heading6>
      {config.identities.length === 0 ? (
        <div className="p-0 rounded-md text-center text-neutral-400">
          No identities configured. Add an identity to get started.
        </div>
      ) : (
        <div className="space-y-8">
          {config.identities.map((identity, index) => (
            <div key={index}>
              <IdentityEditor
                identities={config?.identities}
                identity={identity}
                index={index}
                onUpdate={handleIdentityUpdate}
                onDelete={handleIdentityDelete}
                onAdd={handleAddIdentity}
                isLast={index === config.identities.length - 1}
              />
            </div>
          ))}
        </div>
      )}
    </TextContainer>
  );

  return (
    <TextContainer variant="heading-5" isForm={true}>
      <Heading5 isBorder={true} subheader={'Configure multiple agent identities'}>
        Identities configuration
      </Heading5>

      {isDevMode && <div className="mb-8">{renderDistributionSection()}</div>}
      {<div className="mb-8">{renderIdentitiesSection()}</div>}
    </TextContainer>
  );
};
