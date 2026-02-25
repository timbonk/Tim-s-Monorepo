'use client';

import { AgentTemplate } from '@/app/(dashboard)/agents/types';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { useCallback, useEffect, useState, useRef } from 'react';
import { toast } from 'sonner';
import { useCreateWhatsAppSender } from '../../page.state';
import { AgentSelector } from '../selectors/AgentSelector';
import { MobileNumber, WHATSAPP_SENDER_STATUS } from '../../types';
import { getWhatsAppSenderStatus } from '../../actions';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { Loader2 } from 'lucide-react';

// Extend window type for Facebook SDK
declare global {
  interface Window {
    FB: any;
    fbAsyncInit: () => void;
  }
}

interface CreateWhatsAppSenderDialogProps {
  isOpen: boolean;
  onClose: () => void;
  agents: AgentTemplate[];
  onSuccess: () => void;
  /** When provided, use "only_waba_sharing" mode for existing Twilio numbers */
  existingNumber?: MobileNumber;
}

const META_APP_ID = '1193268756047447';
const META_CONFIG_ID = '1217041633635748';
const META_PARTNER_SOLUTION_ID = '2519967938403360';

const CreateWhatsAppSenderDialog = ({
  isOpen,
  onClose,
  agents,
  onSuccess,
  existingNumber,
}: CreateWhatsAppSenderDialogProps) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);

  // Mode detection: if existingNumber is provided, use "only_waba_sharing" mode
  const isExistingNumberMode = !!existingNumber;

  const [fbSdkLoaded, setFbSdkLoaded] = useState(false);
  const [wabaId, setWabaId] = useState<string>('');
  const [phoneNumber, setPhoneNumber] = useState<string>(existingNumber?.number || '');
  const [profileName, setProfileName] = useState<string>('');
  const [selectedAgent, setSelectedAgent] = useState<AgentTemplate>();
  const [signupCompleted, setSignupCompleted] = useState(false);

  // Polling state
  const [isPolling, setIsPolling] = useState(false);
  const pollingIntervalRef = useRef<NodeJS.Timeout | null>(null);
  const pollingTimeoutRef = useRef<NodeJS.Timeout | null>(null);

  // Pre-fill phone number when existingNumber changes
  useEffect(() => {
    if (existingNumber?.number) {
      setPhoneNumber(existingNumber.number);
    }
  }, [existingNumber]);

  const { mutateAsync: createSender, isPending: isCreating } = useCreateWhatsAppSender();

  // Helper to stop polling and clear all timers
  const stopPolling = useCallback(() => {
    if (pollingIntervalRef.current) {
      clearInterval(pollingIntervalRef.current);
      pollingIntervalRef.current = null;
    }
    if (pollingTimeoutRef.current) {
      clearTimeout(pollingTimeoutRef.current);
      pollingTimeoutRef.current = null;
    }
  }, []);

  // Cleanup polling on unmount
  useEffect(() => stopPolling, [stopPolling]);

  const handleClose = useCallback(() => {
    stopPolling();
    setWabaId('');
    setPhoneNumber('');
    setProfileName('');
    setSelectedAgent(undefined);
    setSignupCompleted(false);
    setIsPolling(false);
    onClose();
  }, [onClose, stopPolling]);

  // Polling logic
  const startPolling = useCallback(
    (sid: string) => {
      if (!accessToken) return;

      setIsPolling(true);

      const poll = async () => {
        try {
          const result = await getWhatsAppSenderStatus(accessToken, sid);

          if (result.status === WHATSAPP_SENDER_STATUS.ONLINE) {
            stopPolling();
            setIsPolling(false);
            toast.success('WhatsApp sender is now online!');
            onSuccess();
            handleClose();
          } else if (result.failed) {
            stopPolling();
            setIsPolling(false);
            toast.error('WhatsApp registration failed. Please try again.');
            handleClose();
          }
        } catch {
          // Continue polling on error
        }
      };

      poll();
      pollingIntervalRef.current = setInterval(poll, 5000);

      // Stop after 2 minutes
      pollingTimeoutRef.current = setTimeout(() => {
        if (pollingIntervalRef.current) {
          stopPolling();
          setIsPolling(false);
          toast.info('Registration is taking longer than expected. Check back later.');
          onSuccess();
          handleClose();
        }
      }, 120000);
    },
    [accessToken, onSuccess, stopPolling, handleClose],
  );

  // Load Facebook SDK
  useEffect(() => {
    if (!isOpen) return;

    if (window.FB) {
      setFbSdkLoaded(true);
      return;
    }

    window.fbAsyncInit = () => {
      window.FB.init({
        appId: META_APP_ID,
        autoLogAppEvents: true,
        xfbml: true,
        version: 'v21.0',
      });
      setFbSdkLoaded(true);
    };

    const script = document.createElement('script');
    script.src = 'https://connect.facebook.net/en_US/sdk.js';
    script.async = true;
    script.defer = true;
    script.crossOrigin = 'anonymous';

    script.onerror = () => {
      toast.error('Failed to load Facebook SDK');
    };

    document.body.appendChild(script);

    return () => {
      if (script.parentNode) {
        document.body.removeChild(script);
      }
    };
  }, [isOpen]);

  // Listen for Meta Embedded Signup events
  useEffect(() => {
    if (!isOpen) return;

    const embeddedSignupInfoListener = (event: MessageEvent) => {
      if (event.origin !== 'https://www.facebook.com') return;

      try {
        const data = typeof event.data === 'string' ? JSON.parse(event.data) : event.data;

        if (data.type === 'WA_EMBEDDED_SIGNUP') {
          if (data.event === 'FINISH') {
            const { waba_id } = data.data;
            setWabaId(waba_id);
            setSignupCompleted(true);
            toast.success('WhatsApp signup completed! Please enter your profile details.');
          } else if (data.event === 'CANCEL') {
            toast.info('WhatsApp signup was cancelled');
          } else if (data.event === 'ERROR') {
            toast.error('Error during WhatsApp signup');
          }
        }
      } catch {
        // Ignore non-JSON messages
      }
    };

    window.addEventListener('message', embeddedSignupInfoListener);
    return () => window.removeEventListener('message', embeddedSignupInfoListener);
  }, [isOpen]);

  const launchEmbeddedSignup = useCallback(() => {
    if (!window.FB) {
      toast.error('Facebook SDK not loaded yet. Please wait and try again.');
      return;
    }

    window.FB.login(() => {}, {
      config_id: META_CONFIG_ID,
      auth_type: 'rerequest',
      response_type: 'code',
      override_default_response_type: true,
      extras: {
        ...(isExistingNumberMode && { featureType: 'only_waba_sharing' }),
        sessionInfoVersion: 3,
        setup: { solutionID: META_PARTNER_SOLUTION_ID },
      },
    });
  }, [isExistingNumberMode]);

  const handleSubmit = useCallback(async () => {
    if (!wabaId || !profileName) {
      toast.error('Please complete the signup and fill in all required fields');
      return;
    }

    if (!phoneNumber) {
      toast.error('Please enter the phone number you registered');
      return;
    }

    try {
      const result = await createSender({
        wabaId,
        phoneNumber,
        profileName,
        // Don't send agentTemplateId in existing number mode to preserve existing assignment
        agentTemplateId: isExistingNumberMode ? undefined : selectedAgent?.id,
      });

      // If status is already ONLINE, we're done
      if (result.whatsapp_sender_status === WHATSAPP_SENDER_STATUS.ONLINE) {
        toast.success('WhatsApp sender registered successfully!');
        onSuccess();
        handleClose();
      } else if (result.whatsapp_sender_sid) {
        // Start polling for status
        toast.info('Registration submitted. Checking status...');
        startPolling(result.whatsapp_sender_sid);
      }
    } catch (error: any) {
      toast.error(error.message || 'Failed to register WhatsApp sender');
    }
  }, [
    wabaId,
    phoneNumber,
    profileName,
    selectedAgent,
    createSender,
    onSuccess,
    startPolling,
    handleClose,
    isExistingNumberMode,
  ]);

  return (
    <Dialog open={isOpen} onOpenChange={handleClose}>
      <DialogContent className="sm:max-w-[525px] max-h-[90vh] flex flex-col">
        <DialogHeader className="border-b pb-4">
          <DialogTitle className="text-xl">
            {isExistingNumberMode ? 'Register as WhatsApp Sender' : 'Add WhatsApp Sender'}
          </DialogTitle>
        </DialogHeader>

        <div className="space-y-6 py-6 flex-1 overflow-y-auto">
          {isPolling ? (
            <div className="flex flex-col items-center justify-center py-8 space-y-4">
              <Loader2 className="h-8 w-8 animate-spin text-primary" />
              <div className="text-sm text-muted-foreground">Checking registration status...</div>
            </div>
          ) : !signupCompleted ? (
            <div className="space-y-4">
              {isExistingNumberMode && (
                <div className="space-y-2 p-3 bg-muted rounded-md">
                  <Label className="text-sm font-medium">Phone Number</Label>
                  <div className="text-sm font-mono">{existingNumber?.number}</div>
                </div>
              )}

              <div className="text-sm text-muted-foreground">
                {isExistingNumberMode
                  ? 'Click the button below to link your WhatsApp Business Account to this phone number.'
                  : 'Click the button below to connect your WhatsApp Business Account through Facebook.'}
              </div>

              <div className="flex justify-center">
                <button
                  onClick={launchEmbeddedSignup}
                  disabled={!fbSdkLoaded}
                  style={{
                    backgroundColor: '#1877f2',
                    border: 0,
                    borderRadius: '4px',
                    color: '#fff',
                    cursor: fbSdkLoaded ? 'pointer' : 'not-allowed',
                    fontFamily: 'Helvetica, Arial, sans-serif',
                    fontSize: '16px',
                    fontWeight: 'bold',
                    height: '40px',
                    padding: '0 24px',
                    opacity: fbSdkLoaded ? 1 : 0.6,
                  }}
                >
                  {fbSdkLoaded ? 'Login with Facebook' : 'Loading...'}
                </button>
              </div>

              <div className="text-xs text-muted-foreground space-y-2">
                <p>This will open a popup where you can:</p>
                <ul className="list-disc list-inside space-y-1 ml-2">
                  <li>Create or select a Meta Business Portfolio</li>
                  <li>Create a WhatsApp Business Account (WABA)</li>
                  {!isExistingNumberMode && <li>Verify your phone number</li>}
                </ul>
                <p className="text-yellow-600 dark:text-yellow-400">
                  Note: Make sure your browser allows popups for this site
                </p>
              </div>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="text-sm text-green-600 dark:text-green-400 font-medium">
                ✓ WhatsApp signup completed successfully!
              </div>

              <div className="space-y-2">
                <Label>WABA ID (WhatsApp Business Account)</Label>
                <Input value={wabaId} disabled className="bg-muted" />
              </div>

              <div className="space-y-2">
                <Label>Phone Number *</Label>
                <Input
                  placeholder="+1234567890 (E.164 format)"
                  value={phoneNumber}
                  onChange={(e) => setPhoneNumber(e.target.value)}
                  disabled={isExistingNumberMode}
                  className={isExistingNumberMode ? 'bg-muted' : ''}
                />
                <div className="text-xs text-muted-foreground">
                  {isExistingNumberMode
                    ? 'This phone number will be registered as a WhatsApp sender'
                    : 'Enter the phone number you registered with WhatsApp (must include country code)'}
                </div>
              </div>

              <div className="space-y-2">
                <Label>Display Name (Profile Name) *</Label>
                <Input
                  placeholder="Your Business Name"
                  value={profileName}
                  onChange={(e) => setProfileName(e.target.value)}
                />
                <div className="text-xs text-muted-foreground">
                  This is how your business will appear to WhatsApp users
                </div>
              </div>

              {!isExistingNumberMode && (
                <div className="space-y-2">
                  <AgentSelector
                    agents={agents}
                    selectedAgent={selectedAgent}
                    onSelect={setSelectedAgent}
                    label="Link to Agent *"
                    description="Select a live agent to handle WhatsApp conversations"
                    emptyMessage="No live agents available. Publish an agent first to link it to this WhatsApp number."
                  />
                </div>
              )}
            </div>
          )}
        </div>

        <DialogFooter className="border-t pt-4">
          <Button variant="outline" onClick={handleClose} disabled={isCreating || isPolling}>
            Cancel
          </Button>
          {signupCompleted && !isPolling && (
            <Button
              onClick={handleSubmit}
              disabled={
                isCreating ||
                !profileName ||
                !phoneNumber ||
                (!isExistingNumberMode && !selectedAgent)
              }
            >
              {isCreating ? 'Creating...' : 'Register WhatsApp Sender'}
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default CreateWhatsAppSenderDialog;
