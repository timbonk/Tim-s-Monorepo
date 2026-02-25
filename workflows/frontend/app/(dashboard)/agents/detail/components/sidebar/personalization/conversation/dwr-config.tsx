import { TextContainer } from '@/components/containers/TextContainer';
import { Heading5, BodySmall } from '@/components/typography/brand';
import { SwitchText } from '@/components/ui/switch-text';
import { Slider } from '@/components/ui/slider';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { useAtom } from 'jotai';
import { selectedAgentAtom } from '@/jotai/agents';
import { Agent, CSATConfig, DWRSmsConfig } from '@/app/(dashboard)/agents/types';
import { useState } from 'react';
import { useIsAgentLocked } from '@/app/(dashboard)/agents/hooks/useIsAgentLocked';

const DEFAULT_CSAT_QUESTION =
  'Please remain on the line to take a short survey. On a scale of {scale_min} to {scale_max} with {scale_max} being very satisfied, how satisfied were you with the service you received today?';
const DEFAULT_CSAT_FEEDBACK_QUESTION = 'Thanks for your feedback. Why did you give {csat_score}?';

export const DWRConfigComponent = () => {
  const [selectedAgent, setSelectedAgent] = useAtom(selectedAgentAtom);
  const [replyWindowError, setReplyWindowError] = useState<string>('');

  // Local state for reply window input - must be declared before any returns
  const [replyWindowInput, setReplyWindowInput] = useState<string>('24');
  const [isReplyWindowFocused, setIsReplyWindowFocused] = useState<boolean>(false);

  // Local state for CSAT scale inputs to allow free typing
  const [scaleMinInput, setScaleMinInput] = useState<string>('1');
  const [scaleMaxInput, setScaleMaxInput] = useState<string>('5');
  const [feedbackThresholdInput, setFeedbackThresholdInput] = useState<string>('3');
  const [isScaleMinFocused, setIsScaleMinFocused] = useState<boolean>(false);
  const [isScaleMaxFocused, setIsScaleMaxFocused] = useState<boolean>(false);
  const [isFeedbackThresholdFocused, setIsFeedbackThresholdFocused] = useState<boolean>(false);
  const [scaleError, setScaleError] = useState<string>('');

  const isAgentDisabled = useIsAgentLocked(selectedAgent);

  if (!selectedAgent) return null;

  const enabled = selectedAgent.voice_config?.dwr_config?.enabled ?? false;
  const trafficPercentage = selectedAgent.voice_config?.dwr_config?.traffic_percentage ?? 100;

  // SMS config values
  const smsConfig = selectedAgent.voice_config?.dwr_config?.sms;
  const smsEnabled = smsConfig?.enabled ?? false;
  const phoneNumber = smsConfig?.phone_number ?? '';
  const replyWindowHours = smsConfig?.reply_window_hours ?? 24;
  const smsTemplate = smsConfig?.template ?? '';
  const smsTrafficPercentage = smsConfig?.traffic_percentage ?? 100;

  // CSAT config values
  const csatConfig = selectedAgent.voice_config?.dwr_config?.csat;
  const csatEnabled = csatConfig?.enabled ?? false;
  const csatScaleMin = csatConfig?.scale_min ?? 1;
  const csatScaleMax = csatConfig?.scale_max ?? 5;
  const csatQuestion = csatConfig?.question ?? DEFAULT_CSAT_QUESTION;
  const csatFeedbackEnabled = csatConfig?.feedback_enabled ?? false;
  const csatFeedbackThreshold = csatConfig?.feedback_threshold ?? 3;
  const csatFeedbackQuestion = csatConfig?.feedback_question ?? DEFAULT_CSAT_FEEDBACK_QUESTION;

  const validateReplyWindow = (hours: number): boolean => {
    return hours >= 1 && hours <= 168;
  };

  const handleTemplateChange = (value: string) => {
    updateDWRConfig({ sms: { template: value } });
  };

  const updateDWRConfig = (updates: {
    enabled?: boolean;
    traffic_percentage?: number;
    sms?: Partial<DWRSmsConfig>;
    csat?: Partial<CSATConfig>;
  }) => {
    setSelectedAgent((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        voice_config: {
          ...prev.voice_config,
          dwr_config: {
            ...(prev.voice_config?.dwr_config || {
              enabled: false,
              traffic_percentage: 100,
            }),
            ...updates,
            sms: {
              ...(prev.voice_config?.dwr_config?.sms || {
                enabled: false,
                reply_window_hours: 24,
              }),
              ...updates.sms,
            },
            csat: {
              ...(prev.voice_config?.dwr_config?.csat || {
                enabled: false,
                scale_min: 1,
                scale_max: 5,
                question: DEFAULT_CSAT_QUESTION,
                feedback_enabled: false,
                feedback_threshold: 3,
                feedback_question: DEFAULT_CSAT_FEEDBACK_QUESTION,
              }),
              ...updates.csat,
            },
          },
        },
      } as Agent;
    });
  };

  const handleEnabledChange = (value: boolean) => {
    updateDWRConfig({ enabled: value });
  };

  const handleTrafficChange = (value: number) => {
    // Clamp and round to avoid floating points
    const clamped = Math.max(0, Math.min(100, Math.round(value)));
    updateDWRConfig({ traffic_percentage: clamped });
  };

  const handleSmsEnabledChange = (value: boolean) => {
    updateDWRConfig({ sms: { enabled: value } });
  };

  const handleSmsTrafficChange = (value: number) => {
    // Clamp and round to avoid floating points
    const clamped = Math.max(0, Math.min(100, Math.round(value)));
    updateDWRConfig({ sms: { traffic_percentage: clamped } });
  };

  const handleReplyWindowChange = (value: string) => {
    // Update local input state immediately for responsive UI
    setReplyWindowInput(value);

    // Only update config if value is valid
    const hours = parseInt(value);
    if (!value || isNaN(hours)) {
      // Allow empty input but show error
      setReplyWindowError(value ? 'Please enter a valid number' : 'Reply window is required');
      return;
    }

    if (!validateReplyWindow(hours)) {
      setReplyWindowError('Reply window must be between 1 and 168 hours');
      return;
    }

    // Valid value - clear error and update config
    setReplyWindowError('');
    updateDWRConfig({ sms: { reply_window_hours: hours } });
  };

  const handleReplyWindowBlur = () => {
    setIsReplyWindowFocused(false);
    // On blur, if input is empty or invalid, reset to last valid value
    const hours = parseInt(replyWindowInput);
    if (!replyWindowInput || isNaN(hours) || !validateReplyWindow(hours)) {
      setReplyWindowInput(String(replyWindowHours));
      setReplyWindowError('');
    }
  };

  // CSAT handlers
  const handleCsatEnabledChange = (value: boolean) => {
    updateDWRConfig({ csat: { enabled: value } });
  };

  const handleCsatScaleMinChange = (value: string) => {
    setScaleMinInput(value);
    const num = parseInt(value);
    if (!isNaN(num) && num >= 1 && num <= 10) {
      // Check if new min would be greater than current max
      if (num > csatScaleMax) {
        setScaleError(`Scale min (${num}) cannot be greater than scale max (${csatScaleMax})`);
      } else if (csatFeedbackEnabled && csatFeedbackThreshold < num) {
        // Check if feedback threshold would be below new min
        setScaleError(
          `Scale min (${num}) cannot be greater than feedback threshold (${csatFeedbackThreshold})`,
        );
      } else {
        setScaleError('');
        updateDWRConfig({ csat: { scale_min: num } });
      }
    }
  };

  const handleCsatScaleMinBlur = () => {
    setIsScaleMinFocused(false);
    const num = parseInt(scaleMinInput);
    // Reset if invalid, greater than max, or would invalidate feedback threshold
    if (
      isNaN(num) ||
      num < 1 ||
      num > 10 ||
      num > csatScaleMax ||
      (csatFeedbackEnabled && csatFeedbackThreshold < num)
    ) {
      setScaleMinInput(String(csatScaleMin));
      setScaleError('');
    }
  };

  const handleCsatScaleMaxChange = (value: string) => {
    setScaleMaxInput(value);
    const num = parseInt(value);
    if (!isNaN(num) && num >= 1 && num <= 10) {
      // Check if new max would be less than current min
      if (num < csatScaleMin) {
        setScaleError(`Scale max (${num}) cannot be less than scale min (${csatScaleMin})`);
      } else if (csatFeedbackEnabled && csatFeedbackThreshold > num) {
        // Check if feedback threshold would be above new max
        setScaleError(
          `Scale max (${num}) cannot be less than feedback threshold (${csatFeedbackThreshold})`,
        );
      } else {
        setScaleError('');
        updateDWRConfig({ csat: { scale_max: num } });
      }
    }
  };

  const handleCsatScaleMaxBlur = () => {
    setIsScaleMaxFocused(false);
    const num = parseInt(scaleMaxInput);
    // Reset if invalid, less than min, or would invalidate feedback threshold
    if (
      isNaN(num) ||
      num < 1 ||
      num > 10 ||
      num < csatScaleMin ||
      (csatFeedbackEnabled && csatFeedbackThreshold > num)
    ) {
      setScaleMaxInput(String(csatScaleMax));
      setScaleError('');
    }
  };

  const handleCsatQuestionChange = (value: string) => {
    updateDWRConfig({ csat: { question: value } });
  };

  const handleCsatFeedbackEnabledChange = (value: boolean) => {
    if (value) {
      // When enabling feedback, ensure threshold is within scale bounds
      const clampedThreshold = Math.max(
        csatScaleMin,
        Math.min(csatScaleMax, csatFeedbackThreshold),
      );
      if (clampedThreshold !== csatFeedbackThreshold) {
        // Auto-adjust threshold to be within bounds
        setFeedbackThresholdInput(String(clampedThreshold));
        updateDWRConfig({
          csat: { feedback_enabled: value, feedback_threshold: clampedThreshold },
        });
      } else {
        updateDWRConfig({ csat: { feedback_enabled: value } });
      }
    } else {
      updateDWRConfig({ csat: { feedback_enabled: value } });
    }
  };

  const handleCsatFeedbackThresholdChange = (value: string) => {
    setFeedbackThresholdInput(value);
    const num = parseInt(value);
    if (!isNaN(num) && num >= 1 && num <= 10) {
      // Validate that threshold is within the scale range
      if (num < csatScaleMin || num > csatScaleMax) {
        setScaleError(
          `Feedback threshold (${num}) must be between scale min (${csatScaleMin}) and scale max (${csatScaleMax})`,
        );
      } else {
        setScaleError('');
        updateDWRConfig({ csat: { feedback_threshold: num } });
      }
    }
  };

  const handleCsatFeedbackThresholdBlur = () => {
    setIsFeedbackThresholdFocused(false);
    const num = parseInt(feedbackThresholdInput);
    // Reset if invalid or outside scale bounds
    if (isNaN(num) || num < 1 || num > 10 || num < csatScaleMin || num > csatScaleMax) {
      setFeedbackThresholdInput(String(csatFeedbackThreshold));
      setScaleError('');
    }
  };

  const handleCsatFeedbackQuestionChange = (value: string) => {
    updateDWRConfig({ csat: { feedback_question: value } });
  };

  return (
    <TextContainer variant="heading-5" isForm>
      <Heading5
        isBorder={true}
        subheader="Capture DWR (Did We Resolve) or CSAT survey at end-of-call."
      >
        DWR / CSAT configuration
      </Heading5>
      <div className="mt-4 space-y-6">
        {/* Voice DWR Section */}
        <div className="space-y-4">
          <SwitchText
            id="dwr-enabled"
            checked={enabled}
            onCheckedChange={handleEnabledChange}
            label="Enable DWR/CSAT voice prompt"
            disabled={isAgentDisabled}
          />
          <div className={`${enabled ? '' : 'opacity-50'}`}>
            <BodySmall className="text-gray-500">
              Sampling percentage: {trafficPercentage}%
            </BodySmall>
            <div className="mt-2">
              <Slider
                value={[trafficPercentage]}
                onValueChange={(v) => handleTrafficChange(v[0])}
                min={0}
                max={100}
                step={5}
                disabled={!enabled || isAgentDisabled}
              />
              <div className="flex justify-between text-xs text-gray-500 mt-1">
                <span>0%</span>
                <span>100%</span>
              </div>
            </div>
          </div>
        </div>

        {/* CSAT Survey Mode Section */}
        <div className={`border-t pt-4 space-y-4 ${enabled ? '' : 'opacity-50'}`}>
          <div className="space-y-2">
            <SwitchText
              id="csat-enabled"
              checked={csatEnabled}
              onCheckedChange={handleCsatEnabledChange}
              label="Enable CSAT survey mode"
              disabled={!enabled || isAgentDisabled}
            />
            <BodySmall className="text-gray-500">
              Replace standard DWR with a numeric satisfaction survey (1-10 scale)
            </BodySmall>
          </div>

          <div className={`space-y-4 ${csatEnabled ? '' : 'opacity-50'}`}>
            {/* Scale Configuration */}
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label htmlFor="csat-scale-min" className="text-sm font-medium">
                  Scale Min
                </Label>
                <Input
                  id="csat-scale-min"
                  type="number"
                  min={1}
                  max={10}
                  value={isScaleMinFocused ? scaleMinInput : String(csatScaleMin)}
                  onChange={(e) => handleCsatScaleMinChange(e.target.value)}
                  onFocus={() => {
                    setIsScaleMinFocused(true);
                    setScaleMinInput(String(csatScaleMin));
                  }}
                  onBlur={handleCsatScaleMinBlur}
                  disabled={!csatEnabled || !enabled || isAgentDisabled}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="csat-scale-max" className="text-sm font-medium">
                  Scale Max
                </Label>
                <Input
                  id="csat-scale-max"
                  type="number"
                  min={1}
                  max={10}
                  value={isScaleMaxFocused ? scaleMaxInput : String(csatScaleMax)}
                  onChange={(e) => handleCsatScaleMaxChange(e.target.value)}
                  onFocus={() => {
                    setIsScaleMaxFocused(true);
                    setScaleMaxInput(String(csatScaleMax));
                  }}
                  onBlur={handleCsatScaleMaxBlur}
                  disabled={!csatEnabled || !enabled || isAgentDisabled}
                />
              </div>
            </div>
            {scaleError && <BodySmall className="text-red-500">{scaleError}</BodySmall>}

            {/* Survey Question */}
            <div className="space-y-2">
              <Label htmlFor="csat-question" className="text-sm font-medium">
                Survey Question
              </Label>
              <Textarea
                id="csat-question"
                rows={3}
                value={csatQuestion}
                onChange={(e) => handleCsatQuestionChange(e.target.value)}
                disabled={!csatEnabled || !enabled || isAgentDisabled}
                placeholder={DEFAULT_CSAT_QUESTION}
              />
              <BodySmall className="text-gray-500">
                Use {'{scale_min}'} and {'{scale_max}'} placeholders for scale values
              </BodySmall>
            </div>

            {/* Feedback Configuration */}
            <div className="space-y-4 border-t pt-4">
              <SwitchText
                id="csat-feedback-enabled"
                checked={csatFeedbackEnabled}
                onCheckedChange={handleCsatFeedbackEnabledChange}
                label="Enable feedback collection"
                disabled={!csatEnabled || !enabled || isAgentDisabled}
              />

              <div className={`space-y-4 ${csatFeedbackEnabled ? '' : 'opacity-50'}`}>
                <div className="space-y-2">
                  <Label htmlFor="csat-feedback-threshold" className="text-sm font-medium">
                    Feedback Threshold
                  </Label>
                  <Input
                    id="csat-feedback-threshold"
                    type="number"
                    min={1}
                    max={10}
                    value={
                      isFeedbackThresholdFocused
                        ? feedbackThresholdInput
                        : String(csatFeedbackThreshold)
                    }
                    onChange={(e) => handleCsatFeedbackThresholdChange(e.target.value)}
                    onFocus={() => {
                      setIsFeedbackThresholdFocused(true);
                      setFeedbackThresholdInput(String(csatFeedbackThreshold));
                    }}
                    onBlur={handleCsatFeedbackThresholdBlur}
                    disabled={!csatFeedbackEnabled || !csatEnabled || !enabled || isAgentDisabled}
                  />
                  <BodySmall className="text-gray-500">
                    Ask for feedback when score is at or below this value
                  </BodySmall>
                </div>

                <div className="space-y-2">
                  <Label htmlFor="csat-feedback-question" className="text-sm font-medium">
                    Feedback Question
                  </Label>
                  <Textarea
                    id="csat-feedback-question"
                    rows={2}
                    value={csatFeedbackQuestion}
                    onChange={(e) => handleCsatFeedbackQuestionChange(e.target.value)}
                    disabled={!csatFeedbackEnabled || !csatEnabled || !enabled || isAgentDisabled}
                    placeholder={DEFAULT_CSAT_FEEDBACK_QUESTION}
                  />
                  <BodySmall className="text-gray-500">
                    Use {'{csat_score}'} to include the caller&apos;s score in the question
                  </BodySmall>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* SMS DWR Section */}
        <div className={`border-t pt-4 space-y-4 ${csatEnabled ? 'opacity-50' : ''}`}>
          <div className="space-y-2">
            <SwitchText
              id="dwr-sms-enabled"
              checked={smsEnabled}
              onCheckedChange={handleSmsEnabledChange}
              label="Enable SMS DWR follow-up"
              disabled={isAgentDisabled || csatEnabled}
            />
            <BodySmall className="text-gray-500">
              Send SMS to capture DWR when voice DWR is not collected and call is resolved{' '}
              {csatEnabled && '(disabled when CSAT mode is active)'}
            </BodySmall>
          </div>
          <div className={`${smsEnabled && !csatEnabled ? '' : 'opacity-50'}`}>
            <BodySmall className="text-gray-500">
              Sampling percentage: {smsTrafficPercentage}%
            </BodySmall>
            <div className="mt-2">
              <Slider
                value={[smsTrafficPercentage]}
                onValueChange={(v) => handleSmsTrafficChange(v[0])}
                min={0}
                max={100}
                step={5}
                disabled={!smsEnabled || isAgentDisabled || csatEnabled}
              />
              <div className="flex justify-between text-xs text-gray-500 mt-1">
                <span>0%</span>
                <span>100%</span>
              </div>
            </div>
          </div>

          <div className={`space-y-4 ${smsEnabled && !csatEnabled ? '' : 'opacity-50'}`}>
            {/* Phone Number Field */}
            <div className="space-y-2">
              <Label htmlFor="dwr-phone-number" className="text-sm font-medium">
                Agent Phone Number
              </Label>
              <Input
                id="dwr-phone-number"
                type="text"
                placeholder={phoneNumber ? undefined : 'Will be configured by admin'}
                value={phoneNumber}
                disabled={true}
              />
              <BodySmall className="text-gray-500">
                {phoneNumber
                  ? 'Phone number configured by admin (E.164 format)'
                  : 'Phone number will be configured by admin in backend'}
              </BodySmall>
            </div>

            {/* Reply Window Field */}
            <div className="space-y-2">
              <Label htmlFor="dwr-reply-window" className="text-sm font-medium">
                Reply Window (hours)
              </Label>
              <Input
                id="dwr-reply-window"
                type="number"
                min={1}
                max={168}
                value={isReplyWindowFocused ? replyWindowInput : String(replyWindowHours)}
                onChange={(e) => handleReplyWindowChange(e.target.value)}
                onFocus={() => setIsReplyWindowFocused(true)}
                onBlur={handleReplyWindowBlur}
                disabled={!smsEnabled || isAgentDisabled || csatEnabled}
                className={replyWindowError ? 'border-red-500' : ''}
              />
              {replyWindowError && (
                <BodySmall className="text-red-500">{replyWindowError}</BodySmall>
              )}
              <BodySmall className="text-gray-500">
                Hours to accept SMS replies (1-168 hours, default: 24)
              </BodySmall>
            </div>

            {/* SMS Template Field */}
            <div className="space-y-2">
              <Label htmlFor="dwr-sms-template" className="text-sm font-medium">
                SMS Template
              </Label>
              <Textarea
                id="dwr-sms-template"
                rows={4}
                value={smsTemplate}
                onChange={(e) => handleTemplateChange(e.target.value)}
                disabled={!smsEnabled || isAgentDisabled || csatEnabled}
                placeholder="Hi {customer_name}, thanks for chatting with {agent_name}! Reply YES or NO if we resolved your issue."
              />
              <BodySmall className="text-gray-500">
                You can reference variables like {'{agent_name}'} and {'{org_name}'}; message will
                be auto-translated when sent.
              </BodySmall>
            </div>
          </div>
        </div>
      </div>
    </TextContainer>
  );
};
