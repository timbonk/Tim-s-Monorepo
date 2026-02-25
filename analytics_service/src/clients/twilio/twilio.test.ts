import { describe, it, expect, vi, beforeEach } from 'vitest';

const IS_LIVE = process.env.LIVE_CLIENT_TESTS === 'true';

// -- Mocked suite --

describe.skipIf(IS_LIVE)('Twilio client (mocked)', () => {
  // -- SDK mocks --
  const mockAccountsCreate = vi.fn();
  const mockServicesCreate = vi.fn();
  const mockServicePhoneNumbersCreate = vi.fn();
  const mockServicePhoneNumbersList = vi.fn();
  const mockTrunksCreate = vi.fn();
  const mockOriginationUrlsCreate = vi.fn();
  const mockCredentialsListsCreate = vi.fn();
  const mockTrunkPhoneNumbersList = vi.fn();
  const mockTrunkPhoneNumbersCreate = vi.fn();
  const mockSipCredentialListsCreate = vi.fn();
  const mockSipCredentialsCreate = vi.fn();
  const mockLocalList = vi.fn();
  const mockMobileList = vi.fn();
  const mockIncomingCreate = vi.fn();
  const mockIncomingList = vi.fn();
  const mockIncomingRemove = vi.fn();
  const mockIncomingUpdate = vi.fn();
  const mockChannelsSendersCreate = vi.fn();
  const mockChannelsSendersFetch = vi.fn();
  const mockChannelsSendersRemove = vi.fn();

  const mockTwilio = vi.fn();

  const buildSdkMock = () => ({
    api: {
      v2010: {
        accounts: Object.assign(
          (sid: string) => ({
            availablePhoneNumbers: (cc: string) => ({
              local: { list: mockLocalList },
              mobile: { list: mockMobileList },
            }),
            incomingPhoneNumbers: Object.assign(
              (sid: string) => ({
                remove: mockIncomingRemove,
                update: mockIncomingUpdate,
              }),
              { create: mockIncomingCreate, list: mockIncomingList },
            ),
            sip: {
              credentialLists: Object.assign(
                (sid: string) => ({
                  credentials: { create: mockSipCredentialsCreate },
                }),
                { create: mockSipCredentialListsCreate },
              ),
            },
          }),
          { create: mockAccountsCreate },
        ),
        account: {
          availablePhoneNumbers: (cc: string) => ({
            local: { list: mockLocalList },
            mobile: { list: mockMobileList },
          }),
          incomingPhoneNumbers: Object.assign(
            (sid: string) => ({
              remove: mockIncomingRemove,
              update: mockIncomingUpdate,
            }),
            { create: mockIncomingCreate, list: mockIncomingList },
          ),
          sip: {
            credentialLists: Object.assign(
              (sid: string) => ({
                credentials: { create: mockSipCredentialsCreate },
              }),
              { create: mockSipCredentialListsCreate },
            ),
          },
        },
      },
    },
    messaging: {
      v1: {
        services: Object.assign(
          (sid: string) => ({
            phoneNumbers: {
              create: mockServicePhoneNumbersCreate,
              list: mockServicePhoneNumbersList,
            },
          }),
          { create: mockServicesCreate },
        ),
      },
      v2: {
        channelsSenders: Object.assign(
          (sid: string) => ({
            fetch: mockChannelsSendersFetch,
            remove: mockChannelsSendersRemove,
          }),
          { create: mockChannelsSendersCreate },
        ),
      },
    },
    trunking: {
      v1: {
        trunks: Object.assign(
          (sid: string) => ({
            originationUrls: { create: mockOriginationUrlsCreate },
            credentialsLists: { create: mockCredentialsListsCreate },
            phoneNumbers: {
              list: mockTrunkPhoneNumbersList,
              create: mockTrunkPhoneNumbersCreate,
            },
          }),
          { create: mockTrunksCreate },
        ),
      },
    },
  });

  beforeEach(() => {
    vi.resetModules();
    vi.resetAllMocks();

    mockTwilio.mockImplementation(() => buildSdkMock());

    vi.doMock('twilio', () => ({
      default: mockTwilio,
    }));

    vi.doMock('src/clients/vault/index.js', () => ({
      getSecret: vi.fn().mockResolvedValue('test-secret'),
      getSecrets: vi.fn().mockImplementation((names: string[]) => {
        return Promise.resolve(Object.fromEntries(names.map((n) => [n, 'test-secret'])));
      }),
    }));

    vi.doMock('src/logger.js', () => ({
      logger: { info: vi.fn(), warn: vi.fn(), error: vi.fn() },
    }));
  });

  // -- createSubaccount --

  describe('createSubaccount', () => {
    it('calls SDK with friendlyName', async () => {
      const account = { sid: 'AC_sub_123', friendlyName: 'My Sub', status: 'active' };
      mockAccountsCreate.mockResolvedValueOnce(account);

      const { createSubaccount } = await import('./index.js');
      const result = await createSubaccount('My Sub');

      expect(result.sid).toBe('AC_sub_123');
      expect(result.friendlyName).toBe('My Sub');
      expect(mockAccountsCreate).toHaveBeenCalledWith({ friendlyName: 'My Sub' });
    });

    it('SDK error propagates', async () => {
      mockAccountsCreate.mockRejectedValueOnce(new Error('auth error'));

      const { createSubaccount } = await import('./index.js');
      await expect(createSubaccount('fail')).rejects.toThrow('auth error');
    });
  });

  // -- messaging --

  describe('messaging', () => {
    it('createMessagingService — uses parent singleton by default', async () => {
      const service = { sid: 'MG_123', friendlyName: 'Test Service' };
      mockServicesCreate.mockResolvedValueOnce(service);

      const { createMessagingService } = await import('./index.js');
      const result = await createMessagingService({ friendlyName: 'Test Service' });

      expect(result.sid).toBe('MG_123');
      expect(mockServicesCreate).toHaveBeenCalledWith({ friendlyName: 'Test Service' });
    });

    it('createMessagingService — uses subaccount creds when provided', async () => {
      mockServicesCreate.mockResolvedValueOnce({ sid: 'MG_sub' });

      const { createMessagingService } = await import('./index.js');
      await createMessagingService(
        { friendlyName: 'Sub Svc' },
        { accountSid: 'AC_sub', authToken: 'sub_token' },
      );

      expect(mockTwilio).toHaveBeenCalledWith('AC_sub', 'sub_token');
      expect(mockServicesCreate).toHaveBeenCalledWith({ friendlyName: 'Sub Svc' });
    });

    it('createMessagingService — passes useInboundWebhookOnNumber when set', async () => {
      mockServicesCreate.mockResolvedValueOnce({ sid: 'MG_456' });

      const { createMessagingService } = await import('./index.js');
      await createMessagingService({
        friendlyName: 'Svc',
        useInboundWebhookOnNumber: true,
      });

      expect(mockServicesCreate).toHaveBeenCalledWith({
        friendlyName: 'Svc',
        useInboundWebhookOnNumber: true,
      });
    });

    it('registerMessagingPhoneNumber — calls SDK with phone number SID', async () => {
      const phoneNumber = { sid: 'PN_123', phoneNumber: '+15551234567' };
      mockServicePhoneNumbersCreate.mockResolvedValueOnce(phoneNumber);

      const { registerMessagingPhoneNumber } = await import('./index.js');
      const result = await registerMessagingPhoneNumber('MG_svc', 'PN_num');

      expect(result.sid).toBe('PN_123');
      expect(mockServicePhoneNumbersCreate).toHaveBeenCalledWith({ phoneNumberSid: 'PN_num' });
    });

    it('listMessagingPhoneNumbers — returns array from SDK', async () => {
      const phoneNumbers = [{ sid: 'PN_1', phoneNumber: '+15551111111' }];
      mockServicePhoneNumbersList.mockResolvedValueOnce(phoneNumbers);

      const { listMessagingPhoneNumbers } = await import('./index.js');
      const result = await listMessagingPhoneNumbers('MG_svc');

      expect(result).toHaveLength(1);
      expect(result[0]?.phoneNumber).toBe('+15551111111');
    });
  });

  // -- trunking --

  describe('trunking', () => {
    it('createTrunk — uses parent singleton by default', async () => {
      const trunk = { sid: 'TK_123', friendlyName: 'My Trunk' };
      mockTrunksCreate.mockResolvedValueOnce(trunk);

      const { createTrunk } = await import('./index.js');
      const result = await createTrunk({ friendlyName: 'My Trunk' });

      expect(result.sid).toBe('TK_123');
      expect(mockTrunksCreate).toHaveBeenCalledWith({ friendlyName: 'My Trunk' });
    });

    it('createTrunk — uses subaccount creds when provided', async () => {
      mockTrunksCreate.mockResolvedValueOnce({ sid: 'TK_sub' });

      const { createTrunk } = await import('./index.js');
      await createTrunk(
        { friendlyName: 'Sub Trunk' },
        { accountSid: 'AC_sub', authToken: 'sub_token' },
      );

      expect(mockTwilio).toHaveBeenCalledWith('AC_sub', 'sub_token');
      expect(mockTrunksCreate).toHaveBeenCalledWith({ friendlyName: 'Sub Trunk' });
    });

    it('createTrunk — passes domainName when set', async () => {
      mockTrunksCreate.mockResolvedValueOnce({ sid: 'TK_456' });

      const { createTrunk } = await import('./index.js');
      await createTrunk({
        friendlyName: 'Trunk',
        domainName: 'example.pstn.twilio.com',
      });

      expect(mockTrunksCreate).toHaveBeenCalledWith({
        friendlyName: 'Trunk',
        domainName: 'example.pstn.twilio.com',
      });
    });

    it('createOriginationUrl — calls SDK with all fields', async () => {
      const origUrl = { sid: 'OU_123', trunkSid: 'TK_trunk', sipUrl: 'sip://example.com' };
      mockOriginationUrlsCreate.mockResolvedValueOnce(origUrl);

      const { createOriginationUrl } = await import('./index.js');
      const result = await createOriginationUrl('TK_trunk', {
        friendlyName: 'Orig URL',
        sipUrl: 'sip://example.com',
        weight: 10,
        priority: 1,
        enabled: true,
      });

      expect(result.sid).toBe('OU_123');
      expect(mockOriginationUrlsCreate).toHaveBeenCalledWith({
        friendlyName: 'Orig URL',
        sipUrl: 'sip://example.com',
        weight: 10,
        priority: 1,
        enabled: true,
      });
    });

    it('attachCredentialList — calls SDK with credential list SID', async () => {
      const mapping = { sid: 'CL_123', trunkSid: 'TK_trunk' };
      mockCredentialsListsCreate.mockResolvedValueOnce(mapping);

      const { attachCredentialList } = await import('./index.js');
      const result = await attachCredentialList('TK_trunk', 'CL_list');

      expect(result.sid).toBe('CL_123');
      expect(mockCredentialsListsCreate).toHaveBeenCalledWith({ credentialListSid: 'CL_list' });
    });

    it('listTrunkPhoneNumbers — returns array from SDK', async () => {
      const phoneNumbers = [{ sid: 'PN_1', phoneNumber: '+15551111111', trunkSid: 'TK_trunk' }];
      mockTrunkPhoneNumbersList.mockResolvedValueOnce(phoneNumbers);

      const { listTrunkPhoneNumbers } = await import('./index.js');
      const result = await listTrunkPhoneNumbers('TK_trunk');

      expect(result).toHaveLength(1);
      expect(result[0]?.phoneNumber).toBe('+15551111111');
    });

    it('associateTrunkPhoneNumber — calls SDK with phone number SID', async () => {
      const phoneNumber = { sid: 'PN_assoc', phoneNumber: '+15552222222', trunkSid: 'TK_trunk' };
      mockTrunkPhoneNumbersCreate.mockResolvedValueOnce(phoneNumber);

      const { associateTrunkPhoneNumber } = await import('./index.js');
      const result = await associateTrunkPhoneNumber('TK_trunk', 'PN_num');

      expect(result.sid).toBe('PN_assoc');
      expect(mockTrunkPhoneNumbersCreate).toHaveBeenCalledWith({ phoneNumberSid: 'PN_num' });
    });

    it('createTrunk — SDK error propagates', async () => {
      mockTrunksCreate.mockRejectedValueOnce(new Error('trunk error'));

      const { createTrunk } = await import('./index.js');
      await expect(createTrunk({ friendlyName: 'fail' })).rejects.toThrow('trunk error');
    });
  });

  // -- sip (parent singleton, optional accountSid) --

  describe('sip', () => {
    it('createSipCredentialList — calls SDK with friendly name', async () => {
      const credList = { sid: 'CL_123', friendlyName: 'My Creds' };
      mockSipCredentialListsCreate.mockResolvedValueOnce(credList);

      const { createSipCredentialList } = await import('./index.js');
      const result = await createSipCredentialList('My Creds');

      expect(result.sid).toBe('CL_123');
      expect(mockSipCredentialListsCreate).toHaveBeenCalledWith({ friendlyName: 'My Creds' });
    });

    it('createSipCredential — calls SDK with username and password', async () => {
      const cred = { sid: 'CR_123', username: 'user1' };
      mockSipCredentialsCreate.mockResolvedValueOnce(cred);

      const { createSipCredential } = await import('./index.js');
      const result = await createSipCredential({
        credentialListSid: 'CL_list',
        username: 'user1',
        password: 'pass123',
      });

      expect(result.sid).toBe('CR_123');
      expect(result.username).toBe('user1');
      expect(mockSipCredentialsCreate).toHaveBeenCalledWith({
        username: 'user1',
        password: 'pass123',
      });
    });
  });

  // -- phoneNumbers (parent singleton) --

  describe('phoneNumbers', () => {
    it('searchLocalPhoneNumbers — calls SDK with converted areaCode', async () => {
      const numbers = [{ phoneNumber: '+15551234567', friendlyName: '(555) 123-4567' }];
      mockLocalList.mockResolvedValueOnce(numbers);

      const { searchLocalPhoneNumbers } = await import('./index.js');
      const result = await searchLocalPhoneNumbers({
        countryCode: 'US',
        areaCode: '555',
        limit: 5,
      });

      expect(result).toHaveLength(1);
      expect(result[0]?.phoneNumber).toBe('+15551234567');
      expect(mockLocalList).toHaveBeenCalledWith({ areaCode: 555, limit: 5 });
    });

    it('searchLocalPhoneNumbers — omits undefined optional fields', async () => {
      mockLocalList.mockResolvedValueOnce([]);

      const { searchLocalPhoneNumbers } = await import('./index.js');
      await searchLocalPhoneNumbers({ countryCode: 'US' });

      expect(mockLocalList).toHaveBeenCalledWith({});
    });

    it('searchMobilePhoneNumbers — calls SDK for mobile numbers', async () => {
      const numbers = [{ phoneNumber: '+447911123456', friendlyName: '07911 123456' }];
      mockMobileList.mockResolvedValueOnce(numbers);

      const { searchMobilePhoneNumbers } = await import('./index.js');
      const result = await searchMobilePhoneNumbers({ countryCode: 'GB' });

      expect(result).toHaveLength(1);
      expect(result[0]?.phoneNumber).toBe('+447911123456');
      expect(mockMobileList).toHaveBeenCalledWith({});
    });

    it('purchasePhoneNumber — calls SDK with phone number', async () => {
      const purchased = { sid: 'PN_purchased', phoneNumber: '+15551234567' };
      mockIncomingCreate.mockResolvedValueOnce(purchased);

      const { purchasePhoneNumber } = await import('./index.js');
      const result = await purchasePhoneNumber({ phoneNumber: '+15551234567' });

      expect(result.sid).toBe('PN_purchased');
      expect(mockIncomingCreate).toHaveBeenCalledWith({ phoneNumber: '+15551234567' });
    });

    it('purchasePhoneNumber — passes friendlyName when set', async () => {
      mockIncomingCreate.mockResolvedValueOnce({ sid: 'PN_named' });

      const { purchasePhoneNumber } = await import('./index.js');
      await purchasePhoneNumber({
        phoneNumber: '+15551234567',
        friendlyName: 'My Number',
      });

      expect(mockIncomingCreate).toHaveBeenCalledWith({
        phoneNumber: '+15551234567',
        friendlyName: 'My Number',
      });
    });

    it('listPhoneNumbers — calls SDK and returns array', async () => {
      const numbers = [{ sid: 'PN_1', phoneNumber: '+15551111111' }];
      mockIncomingList.mockResolvedValueOnce(numbers);

      const { listPhoneNumbers } = await import('./index.js');
      const result = await listPhoneNumbers();

      expect(result).toHaveLength(1);
      expect(result[0]?.sid).toBe('PN_1');
      expect(mockIncomingList).toHaveBeenCalledWith({});
    });

    it('listPhoneNumbers — passes filter args', async () => {
      mockIncomingList.mockResolvedValueOnce([]);

      const { listPhoneNumbers } = await import('./index.js');
      await listPhoneNumbers({ phoneNumber: '+1555*' });

      expect(mockIncomingList).toHaveBeenCalledWith({ phoneNumber: '+1555*' });
    });

    it('removePhoneNumber — calls SDK remove and returns void', async () => {
      mockIncomingRemove.mockResolvedValueOnce(true);

      const { removePhoneNumber } = await import('./index.js');
      const result = await removePhoneNumber('PN_delete');

      expect(result).toBeUndefined();
      expect(mockIncomingRemove).toHaveBeenCalled();
    });

    it('transferPhoneNumber — calls SDK update with target accountSid', async () => {
      const transferred = { sid: 'PN_xfer', phoneNumber: '+15553333333' };
      mockIncomingUpdate.mockResolvedValueOnce(transferred);

      const { transferPhoneNumber } = await import('./index.js');
      const result = await transferPhoneNumber('PN_xfer', 'AC_target');

      expect(result.sid).toBe('PN_xfer');
      expect(mockIncomingUpdate).toHaveBeenCalledWith({ accountSid: 'AC_target' });
    });

    it('removePhoneNumber — SDK error propagates', async () => {
      mockIncomingRemove.mockRejectedValueOnce(new Error('not found'));

      const { removePhoneNumber } = await import('./index.js');
      await expect(removePhoneNumber('PN_bad')).rejects.toThrow('not found');
    });
  });

  // -- whatsapp --

  describe('whatsapp', () => {
    it('createWhatsappSender — uses parent singleton by default', async () => {
      const sender = { sid: 'WA_123', senderId: 'whatsapp:+15551234567', status: 'pending' };
      mockChannelsSendersCreate.mockResolvedValueOnce(sender);

      const { createWhatsappSender } = await import('./index.js');
      const result = await createWhatsappSender({ senderId: 'whatsapp:+15551234567' });

      expect(result.sid).toBe('WA_123');
      expect(result.senderId).toBe('whatsapp:+15551234567');
      expect(mockChannelsSendersCreate).toHaveBeenCalledWith({
        senderId: 'whatsapp:+15551234567',
      });
    });

    it('createWhatsappSender — uses subaccount creds when provided', async () => {
      mockChannelsSendersCreate.mockResolvedValueOnce({ sid: 'WA_sub' });

      const { createWhatsappSender } = await import('./index.js');
      await createWhatsappSender(
        { senderId: 'whatsapp:+15551234567' },
        { accountSid: 'AC_sub', authToken: 'sub_token' },
      );

      expect(mockTwilio).toHaveBeenCalledWith('AC_sub', 'sub_token');
      expect(mockChannelsSendersCreate).toHaveBeenCalledWith({
        senderId: 'whatsapp:+15551234567',
      });
    });

    it('createWhatsappSender — passes configuration when set', async () => {
      mockChannelsSendersCreate.mockResolvedValueOnce({ sid: 'WA_456' });

      const { createWhatsappSender } = await import('./index.js');
      await createWhatsappSender({
        senderId: 'whatsapp:+15551234567',
        configuration: { wabaId: 'WABA_123' },
      });

      expect(mockChannelsSendersCreate).toHaveBeenCalledWith({
        senderId: 'whatsapp:+15551234567',
        configuration: { wabaId: 'WABA_123' },
      });
    });

    it('fetchWhatsappSender — calls SDK fetch', async () => {
      const sender = { sid: 'WA_456', senderId: 'whatsapp:+15559999999', status: 'active' };
      mockChannelsSendersFetch.mockResolvedValueOnce(sender);

      const { fetchWhatsappSender } = await import('./index.js');
      const result = await fetchWhatsappSender('WA_456');

      expect(result.sid).toBe('WA_456');
      expect(mockChannelsSendersFetch).toHaveBeenCalled();
    });

    it('deleteWhatsappSender — calls SDK remove and returns void', async () => {
      mockChannelsSendersRemove.mockResolvedValueOnce(true);

      const { deleteWhatsappSender } = await import('./index.js');
      const result = await deleteWhatsappSender('WA_789');

      expect(result).toBeUndefined();
      expect(mockChannelsSendersRemove).toHaveBeenCalled();
    });

    it('deleteWhatsappSender — SDK error propagates', async () => {
      mockChannelsSendersRemove.mockRejectedValueOnce(new Error('server error'));

      const { deleteWhatsappSender } = await import('./index.js');
      await expect(deleteWhatsappSender('WA_bad')).rejects.toThrow('server error');
    });
  });

  // -- parent singleton --

  describe('parent singleton', () => {
    it('reads credentials from vault on first call', async () => {
      const { getSecrets } = await import('src/clients/vault/index.js');
      const mockGetSecrets = vi.mocked(getSecrets);
      mockGetSecrets.mockResolvedValueOnce({
        TWILIO_ACCOUNT_SID: 'AC_vault_sid',
        TWILIO_AUTH_TOKEN: 'vault_token',
      });

      mockAccountsCreate.mockResolvedValueOnce({ sid: 'AC_from_vault' });

      const { createSubaccount } = await import('./index.js');
      await createSubaccount('Vault Test');

      expect(mockGetSecrets).toHaveBeenCalledWith(['TWILIO_ACCOUNT_SID', 'TWILIO_AUTH_TOKEN']);
      expect(mockTwilio).toHaveBeenCalledWith('AC_vault_sid', 'vault_token');
      expect(mockAccountsCreate).toHaveBeenCalledWith({ friendlyName: 'Vault Test' });
    });
  });

  // -- getAccount subaccount targeting --

  describe('subaccount targeting via accountSid', () => {
    it('uses accounts(subSid) when accountSid provided', async () => {
      const mockSubAccountIncomingCreate = vi.fn().mockResolvedValueOnce({
        sid: 'PN_sub',
        phoneNumber: '+15559999999',
      });

      const mockSubAccount = {
        incomingPhoneNumbers: Object.assign(vi.fn(), {
          create: mockSubAccountIncomingCreate,
          list: vi.fn(),
        }),
        availablePhoneNumbers: vi.fn(),
        sip: { credentialLists: vi.fn() },
      };

      const mockAccounts = vi.fn().mockReturnValue(mockSubAccount);

      mockTwilio.mockImplementation(() => ({
        api: {
          v2010: {
            accounts: Object.assign(mockAccounts, { create: mockAccountsCreate }),
            account: {
              incomingPhoneNumbers: Object.assign(vi.fn(), {
                create: mockIncomingCreate,
                list: mockIncomingList,
              }),
              availablePhoneNumbers: vi.fn(),
              sip: { credentialLists: vi.fn() },
            },
          },
        },
      }));

      const { purchasePhoneNumber } = await import('./index.js');
      const result = await purchasePhoneNumber({ phoneNumber: '+15559999999' }, 'AC_sub_target');

      expect(result.sid).toBe('PN_sub');
      expect(mockAccounts).toHaveBeenCalledWith('AC_sub_target');
      expect(mockSubAccountIncomingCreate).toHaveBeenCalledWith({
        phoneNumber: '+15559999999',
      });
    });

    it('uses default account when no accountSid provided', async () => {
      mockIncomingCreate.mockResolvedValueOnce({
        sid: 'PN_default',
        phoneNumber: '+15558888888',
      });

      const { purchasePhoneNumber } = await import('./index.js');
      const result = await purchasePhoneNumber({ phoneNumber: '+15558888888' });

      expect(result.sid).toBe('PN_default');
      expect(mockIncomingCreate).toHaveBeenCalledWith({ phoneNumber: '+15558888888' });
    });
  });

  // -- getSdk with creds --

  describe('getSdk with subaccount creds', () => {
    it('subdomain functions create fresh SDK with creds', async () => {
      mockTrunksCreate.mockResolvedValueOnce({ sid: 'TK_creds' });

      const { createTrunk } = await import('./index.js');
      await createTrunk(
        { friendlyName: 'Creds Trunk' },
        { accountSid: 'AC_sub_creds', authToken: 'sub_creds_token' },
      );

      expect(mockTwilio).toHaveBeenCalledWith('AC_sub_creds', 'sub_creds_token');
    });

    it('subdomain functions use parent singleton when no creds', async () => {
      const { getSecrets } = await import('src/clients/vault/index.js');
      const mockGetSecrets = vi.mocked(getSecrets);
      mockGetSecrets.mockResolvedValueOnce({
        TWILIO_ACCOUNT_SID: 'AC_parent',
        TWILIO_AUTH_TOKEN: 'parent_token',
      });

      mockTrunksCreate.mockResolvedValueOnce({ sid: 'TK_parent' });

      const { createTrunk } = await import('./index.js');
      await createTrunk({ friendlyName: 'Parent Trunk' });

      expect(mockGetSecrets).toHaveBeenCalledWith(['TWILIO_ACCOUNT_SID', 'TWILIO_AUTH_TOKEN']);
      expect(mockTwilio).toHaveBeenCalledWith('AC_parent', 'parent_token');
    });
  });
});

// -- Live suite --

describe.runIf(IS_LIVE)('Twilio client (live)', () => {
  const getCleanupSdk = async () => {
    const Twilio = (await import('twilio')).default;
    const { getSecrets } = await import('src/clients/vault/index.js');
    const secrets = await getSecrets(['TWILIO_ACCOUNT_SID', 'TWILIO_AUTH_TOKEN'] as const);
    return Twilio(secrets.TWILIO_ACCOUNT_SID, secrets.TWILIO_AUTH_TOKEN);
  };

  const uniqueName = (prefix: string) => `${prefix}-${Date.now()}`;

  // -- read-only --

  it(
    'searchLocalPhoneNumbers — returns available phone numbers',
    { timeout: 120_000 },
    async () => {
      const { searchLocalPhoneNumbers } = await import('./index.js');
      const numbers = await searchLocalPhoneNumbers({
        countryCode: 'US',
        limit: 3,
      });

      expect(numbers.length).toBeGreaterThan(0);
      expect(numbers.length).toBeLessThanOrEqual(3);
      const first = numbers[0];
      expect(first).toBeDefined();
      expect(first?.phoneNumber).toMatch(/^\+1/);
      expect(first?.isoCountry).toBe('US');
    },
  );

  it(
    'searchMobilePhoneNumbers — returns available mobile numbers',
    { timeout: 120_000 },
    async () => {
      const { searchMobilePhoneNumbers } = await import('./index.js');
      const numbers = await searchMobilePhoneNumbers({
        countryCode: 'GB',
        limit: 3,
      });

      expect(numbers.length).toBeGreaterThan(0);
      expect(numbers.length).toBeLessThanOrEqual(3);
      const first = numbers[0];
      expect(first).toBeDefined();
      expect(first?.phoneNumber).toMatch(/^\+44/);
      expect(first?.isoCountry).toBe('GB');
    },
  );

  it('listPhoneNumbers — returns array', { timeout: 120_000 }, async () => {
    const { listPhoneNumbers } = await import('./index.js');
    const numbers = await listPhoneNumbers();

    expect(Array.isArray(numbers)).toBe(true);
  });

  // -- subaccount chain --

  it(
    'createSubaccount + subaccount targeting (v2010 accountSid + subdomain creds)',
    { timeout: 120_000 },
    async () => {
      const { createSubaccount, listPhoneNumbers, createTrunk } = await import('./index.js');
      const name = uniqueName('live-test-subaccount');

      const account = await createSubaccount(name);

      expect(account.sid).toMatch(/^AC/);
      expect(account.friendlyName).toBe(name);
      expect(account.status).toBe('active');

      // v2010 targeting: list phone numbers on the subaccount via accountSid
      const subNumbers = await listPhoneNumbers(undefined, account.sid);

      expect(Array.isArray(subNumbers)).toBe(true);
      expect(subNumbers).toHaveLength(0);

      // Subdomain targeting: create trunk using subaccount creds
      const creds = { accountSid: account.sid, authToken: account.authToken };
      const trunk = await createTrunk({ friendlyName: uniqueName('live-test-sub-trunk') }, creds);

      expect(trunk.sid).toMatch(/^TK/);
      expect(trunk.accountSid).toBe(account.sid);

      // Cleanup: delete trunk (via subaccount creds), then close subaccount
      const Twilio = (await import('twilio')).default;
      const subSdk = Twilio(account.sid, account.authToken);
      await subSdk.trunking.v1.trunks(trunk.sid).remove();

      const sdk = await getCleanupSdk();
      await sdk.api.v2010.accounts(account.sid).update({ status: 'closed' });
    },
  );

  // -- SIP chain --

  it('createSipCredentialList + createSipCredential', { timeout: 120_000 }, async () => {
    const { createSipCredentialList, createSipCredential } = await import('./index.js');
    const name = uniqueName('live-test-cred-list');

    const credList = await createSipCredentialList(name);

    expect(credList.sid).toMatch(/^CL/);
    expect(credList.friendlyName).toBe(name);

    const cred = await createSipCredential({
      credentialListSid: credList.sid,
      username: 'live_test_user',
      password: 'LiveTestPass123!',
    });

    expect(cred.sid).toMatch(/^CR/);
    expect(cred.username).toBe('live_test_user');

    // Cleanup: delete credential list (cascades credentials)
    const sdk = await getCleanupSdk();
    await sdk.sip.credentialLists(credList.sid).remove();
  });

  // -- Trunking chain --

  it(
    'createTrunk + createOriginationUrl + attachCredentialList + listTrunkPhoneNumbers',
    { timeout: 120_000 },
    async () => {
      const {
        createTrunk,
        createOriginationUrl,
        createSipCredentialList,
        attachCredentialList,
        listTrunkPhoneNumbers,
      } = await import('./index.js');
      const suffix = Date.now();

      const trunk = await createTrunk({ friendlyName: `live-test-trunk-${suffix}` });

      expect(trunk.sid).toMatch(/^TK/);
      expect(trunk.friendlyName).toBe(`live-test-trunk-${suffix}`);

      const origUrl = await createOriginationUrl(trunk.sid, {
        friendlyName: `live-test-orig-url-${suffix}`,
        sipUrl: 'sip:test@example.com',
        weight: 10,
        priority: 1,
        enabled: true,
      });

      expect(origUrl.sid).toMatch(/^OU/);
      expect(origUrl.sipUrl).toBe('sip:test@example.com');
      expect(origUrl.weight).toBe(10);
      expect(origUrl.priority).toBe(1);
      expect(origUrl.enabled).toBe(true);

      const credList = await createSipCredentialList(`live-test-trunk-cred-list-${suffix}`);
      const attached = await attachCredentialList(trunk.sid, credList.sid);

      expect(attached.sid).toBeDefined();

      const trunkNumbers = await listTrunkPhoneNumbers(trunk.sid);

      expect(Array.isArray(trunkNumbers)).toBe(true);
      expect(trunkNumbers).toHaveLength(0);

      // Cleanup
      const sdk = await getCleanupSdk();
      await sdk.trunking.v1.trunks(trunk.sid).remove();
      await sdk.sip.credentialLists(credList.sid).remove();
    },
  );

  // -- Messaging chain --

  it('createMessagingService + listMessagingPhoneNumbers', { timeout: 120_000 }, async () => {
    const { createMessagingService, listMessagingPhoneNumbers } = await import('./index.js');
    const name = uniqueName('live-test-messaging-svc');

    const service = await createMessagingService({ friendlyName: name });

    expect(service.sid).toMatch(/^MG/);
    expect(service.friendlyName).toBe(name);

    const phoneNumbers = await listMessagingPhoneNumbers(service.sid);

    expect(Array.isArray(phoneNumbers)).toBe(true);
    expect(phoneNumbers).toHaveLength(0);

    // Cleanup
    const sdk = await getCleanupSdk();
    await sdk.messaging.v1.services(service.sid).remove();
  });
});
