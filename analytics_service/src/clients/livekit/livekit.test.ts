import { describe, it, expect, vi, beforeEach } from 'vitest';

const IS_LIVE = process.env.LIVE_CLIENT_TESTS === 'true';

// -- Mocked suite --

describe.skipIf(IS_LIVE)('LiveKit client (mocked)', () => {
  const mockCreateSipInboundTrunk = vi.fn();
  const mockCreateSipOutboundTrunk = vi.fn();
  const mockDeleteSipTrunk = vi.fn();
  const mockListSipOutboundTrunk = vi.fn();
  const mockUpdateSipOutboundTrunkFields = vi.fn();
  const mockAddGrant = vi.fn();
  const mockToJwt = vi.fn().mockResolvedValue('mock-jwt-token');
  let lastTokenInstance: { addGrant: unknown; toJwt: unknown; roomConfig: unknown };

  beforeEach(() => {
    vi.resetModules();
    vi.resetAllMocks();
    mockToJwt.mockResolvedValue('mock-jwt-token');

    vi.doMock('src/clients/vault/index.js', () => ({
      getSecrets: vi.fn().mockResolvedValue({
        LIVEKIT_API_KEY: 'test-api-key',
        LIVEKIT_API_SECRET: 'test-api-secret',
        LIVEKIT_URL: 'wss://test.livekit.cloud',
      }),
    }));

    vi.doMock('src/logger.js', () => ({
      logger: { info: vi.fn(), warn: vi.fn(), error: vi.fn() },
    }));

    vi.doMock('livekit-server-sdk', () => ({
      SipClient: vi.fn(function () {
        return {
          createSipInboundTrunk: mockCreateSipInboundTrunk,
          createSipOutboundTrunk: mockCreateSipOutboundTrunk,
          deleteSipTrunk: mockDeleteSipTrunk,
          listSipOutboundTrunk: mockListSipOutboundTrunk,
          updateSipOutboundTrunkFields: mockUpdateSipOutboundTrunkFields,
        };
      }),
      AccessToken: vi.fn(function () {
        lastTokenInstance = {
          addGrant: mockAddGrant,
          toJwt: mockToJwt,
          roomConfig: undefined,
        };
        return lastTokenInstance;
      }),
      RoomAgentDispatch: vi.fn(function (data: Record<string, unknown>) {
        return data;
      }),
      RoomConfiguration: vi.fn(function (data: Record<string, unknown>) {
        return data;
      }),
    }));

    vi.doMock('@livekit/protocol', () => ({
      SIPTransport: {
        SIP_TRANSPORT_AUTO: 0,
        SIP_TRANSPORT_UDP: 1,
        SIP_TRANSPORT_TCP: 2,
        SIP_TRANSPORT_TLS: 3,
      },
    }));
  });

  it('createInboundTrunk — calls SipClient with correct args', async () => {
    const fakeTrunk = { sipTrunkId: 'trunk-in-1', name: 'Test Inbound' };
    mockCreateSipInboundTrunk.mockResolvedValue(fakeTrunk);

    const { createInboundTrunk } = await import('./index.js');
    const result = await createInboundTrunk({
      name: 'Test Inbound',
      numbers: ['+15551234567'],
      allowedAddresses: ['1.2.3.4'],
      authUsername: 'user',
      authPassword: 'pass',
    });

    expect(result).toBe(fakeTrunk);
    expect(mockCreateSipInboundTrunk).toHaveBeenCalledWith('Test Inbound', ['+15551234567'], {
      allowedAddresses: ['1.2.3.4'],
      authUsername: 'user',
      authPassword: 'pass',
    });
  });

  it('createInboundTrunk — omits undefined optional fields', async () => {
    mockCreateSipInboundTrunk.mockResolvedValue({ sipTrunkId: 'trunk-in-2' });

    const { createInboundTrunk } = await import('./index.js');
    await createInboundTrunk({ name: 'Minimal', numbers: ['+15551234567'] });

    expect(mockCreateSipInboundTrunk).toHaveBeenCalledWith('Minimal', ['+15551234567'], {});
  });

  it('createOutboundTrunk — calls SipClient with correct args', async () => {
    const fakeTrunk = { sipTrunkId: 'trunk-out-1', name: 'Test Outbound' };
    mockCreateSipOutboundTrunk.mockResolvedValue(fakeTrunk);

    const { createOutboundTrunk } = await import('./index.js');
    const result = await createOutboundTrunk({
      name: 'Test Outbound',
      address: 'sip.example.com',
      numbers: ['+15551234567'],
      authUsername: 'user',
      authPassword: 'pass',
    });

    expect(result).toBe(fakeTrunk);
    expect(mockCreateSipOutboundTrunk).toHaveBeenCalledWith(
      'Test Outbound',
      'sip.example.com',
      ['+15551234567'],
      {
        transport: 0, // SIP_TRANSPORT_AUTO
        authUsername: 'user',
        authPassword: 'pass',
      },
    );
  });

  it('deleteTrunk — calls SipClient.deleteSipTrunk', async () => {
    mockDeleteSipTrunk.mockResolvedValue({ sipTrunkId: 'trunk-del-1' });

    const { deleteTrunk } = await import('./index.js');
    await deleteTrunk('trunk-del-1');

    expect(mockDeleteSipTrunk).toHaveBeenCalledWith('trunk-del-1');
  });

  it('getOutboundTrunk — returns trunk when found', async () => {
    const fakeTrunk = { sipTrunkId: 'trunk-get-1', name: 'Found Trunk' };
    mockListSipOutboundTrunk.mockResolvedValue([fakeTrunk]);

    const { getOutboundTrunk } = await import('./index.js');
    const result = await getOutboundTrunk('trunk-get-1');

    expect(result).toBe(fakeTrunk);
    expect(mockListSipOutboundTrunk).toHaveBeenCalledWith({ trunkIds: ['trunk-get-1'] });
  });

  it('getOutboundTrunk — returns null when not found', async () => {
    mockListSipOutboundTrunk.mockResolvedValue([]);

    const { getOutboundTrunk } = await import('./index.js');
    const result = await getOutboundTrunk('trunk-missing');

    expect(result).toBeNull();
  });

  it('updateOutboundTrunkAddress — calls updateSipOutboundTrunkFields with address', async () => {
    const updatedTrunk = { sipTrunkId: 'trunk-upd-1', address: 'new.sip.com', name: 'Trunk' };
    mockUpdateSipOutboundTrunkFields.mockResolvedValue(updatedTrunk);

    const { updateOutboundTrunkAddress } = await import('./index.js');
    const result = await updateOutboundTrunkAddress('trunk-upd-1', 'new.sip.com');

    expect(result).toBe(updatedTrunk);
    expect(mockUpdateSipOutboundTrunkFields).toHaveBeenCalledWith('trunk-upd-1', {
      address: 'new.sip.com',
    });
  });

  it('createParticipantToken — creates token with correct grants', async () => {
    const { createParticipantToken } = await import('./index.js');
    const { AccessToken } = await import('livekit-server-sdk');

    const jwt = await createParticipantToken({ identity: 'user-123', roomName: 'room-abc' });

    expect(jwt).toBe('mock-jwt-token');
    expect(AccessToken).toHaveBeenCalledWith('test-api-key', 'test-api-secret', {
      identity: 'user-123',
    });

    expect(mockAddGrant).toHaveBeenCalledWith({
      roomJoin: true,
      room: 'room-abc',
      canPublish: true,
      canPublishData: true,
      canSubscribe: true,
    });
    expect(lastTokenInstance.roomConfig).toBeUndefined();
  });

  it('createParticipantToken — sets roomConfig with agent dispatch', async () => {
    const { createParticipantToken } = await import('./index.js');
    const { AccessToken, RoomConfiguration, RoomAgentDispatch } =
      await import('livekit-server-sdk');

    await createParticipantToken({
      identity: 'user-456',
      roomName: 'room-xyz',
      agentName: 'my-agent',
      metadata: '{"key":"value"}',
      ttl: '2h',
    });

    expect(AccessToken).toHaveBeenCalledWith('test-api-key', 'test-api-secret', {
      identity: 'user-456',
      ttl: '2h',
      metadata: '{"key":"value"}',
    });

    expect(RoomAgentDispatch).toHaveBeenCalledWith({ agentName: 'my-agent' });
    expect(RoomConfiguration).toHaveBeenCalledWith({
      agents: [{ agentName: 'my-agent' }],
    });

    expect(lastTokenInstance.roomConfig).toEqual({
      agents: [{ agentName: 'my-agent' }],
    });
  });
});

describe.skipIf(IS_LIVE)('LiveKit providers (mocked)', () => {
  const mockCreateSipInboundTrunk = vi.fn();
  const mockCreateSipOutboundTrunk = vi.fn();
  const mockDeleteSipTrunk = vi.fn();

  beforeEach(() => {
    vi.resetModules();
    vi.resetAllMocks();

    vi.doMock('src/clients/vault/index.js', () => ({
      getSecrets: vi.fn().mockResolvedValue({
        LIVEKIT_API_KEY: 'test-api-key',
        LIVEKIT_API_SECRET: 'test-api-secret',
        LIVEKIT_URL: 'wss://test.livekit.cloud',
      }),
    }));

    vi.doMock('src/logger.js', () => ({
      logger: { info: vi.fn(), warn: vi.fn(), error: vi.fn() },
    }));

    vi.doMock('livekit-server-sdk', () => ({
      SipClient: vi.fn(function () {
        return {
          createSipInboundTrunk: mockCreateSipInboundTrunk,
          createSipOutboundTrunk: mockCreateSipOutboundTrunk,
          deleteSipTrunk: mockDeleteSipTrunk,
        };
      }),
      AccessToken: vi.fn(function () {
        return {};
      }),
      RoomAgentDispatch: vi.fn(function () {
        return {};
      }),
      RoomConfiguration: vi.fn(function () {
        return {};
      }),
    }));

    vi.doMock('@livekit/protocol', () => ({
      SIPTransport: {
        SIP_TRANSPORT_AUTO: 0,
      },
    }));
  });

  it('createTelnyxTrunks — creates both trunks with Telnyx config', async () => {
    mockCreateSipInboundTrunk.mockResolvedValue({ sipTrunkId: 'telnyx-in-1' });
    mockCreateSipOutboundTrunk.mockResolvedValue({ sipTrunkId: 'telnyx-out-1' });

    const { createTelnyxTrunks } = await import('./providers.js');
    const result = await createTelnyxTrunks({
      name: 'Telnyx Trunk',
      numbers: ['+15551234567'],
      authUsername: 'telnyx-user',
      authPassword: 'telnyx-pass',
    });

    expect(result).toEqual({
      inboundTrunkId: 'telnyx-in-1',
      outboundTrunkId: 'telnyx-out-1',
    });

    // Inbound — no auth (matches Python service)
    expect(mockCreateSipInboundTrunk).toHaveBeenCalledWith('Telnyx Trunk', ['+15551234567'], {});

    // Outbound — auth credentials for Telnyx SIP registration
    expect(mockCreateSipOutboundTrunk).toHaveBeenCalledWith(
      'Telnyx Trunk',
      'sip.telnyx.com',
      ['+15551234567'],
      expect.objectContaining({
        authUsername: 'telnyx-user',
        authPassword: 'telnyx-pass',
      }),
    );
  });

  it('createTwilioTrunks — creates both trunks with Twilio config', async () => {
    mockCreateSipInboundTrunk.mockResolvedValue({ sipTrunkId: 'twilio-in-1' });
    mockCreateSipOutboundTrunk.mockResolvedValue({ sipTrunkId: 'twilio-out-1' });

    const { createTwilioTrunks } = await import('./providers.js');
    const result = await createTwilioTrunks({
      name: 'Twilio Trunk',
      numbers: ['+15559876543'],
      authUsername: 'twilio-user',
      authPassword: 'twilio-pass',
      address: 'my-trunk.pstn.twilio.com',
    });

    expect(result).toEqual({
      inboundTrunkId: 'twilio-in-1',
      outboundTrunkId: 'twilio-out-1',
    });

    // Inbound — IP allowlist only, no auth
    expect(mockCreateSipInboundTrunk).toHaveBeenCalledWith(
      'Twilio Trunk',
      ['+15559876543'],
      expect.objectContaining({
        allowedAddresses: expect.arrayContaining(['54.172.60.0/30']),
      }),
    );
    const inboundOpts = mockCreateSipInboundTrunk.mock.calls[0]![2];
    expect(inboundOpts.authUsername).toBeUndefined();
    expect(inboundOpts.authPassword).toBeUndefined();

    // Outbound — auth credentials for Twilio SIP registration
    expect(mockCreateSipOutboundTrunk).toHaveBeenCalledWith(
      'Twilio Trunk',
      'my-trunk.pstn.twilio.com',
      ['+15559876543'],
      expect.objectContaining({
        authUsername: 'twilio-user',
        authPassword: 'twilio-pass',
      }),
    );
  });
});

// -- Live suite --

describe.runIf(IS_LIVE)('LiveKit client (live)', () => {
  it('outbound trunk — create, get, delete', { timeout: 30_000 }, async () => {
    const { createOutboundTrunk, deleteTrunk, getOutboundTrunk } = await import('./index.js');

    const trunk = await createOutboundTrunk({
      name: 'live-test-outbound',
      address: 'sip.example.com',
      numbers: ['+15550000000'],
    });
    try {
      expect(trunk.sipTrunkId).toBeTruthy();

      const fetched = await getOutboundTrunk(trunk.sipTrunkId);
      expect(fetched).not.toBeNull();
      expect(fetched?.sipTrunkId).toBe(trunk.sipTrunkId);
    } finally {
      await deleteTrunk(trunk.sipTrunkId);
    }

    const deleted = await getOutboundTrunk(trunk.sipTrunkId);
    expect(deleted).toBeNull();
  });

  it('inbound trunk — create and delete', { timeout: 30_000 }, async () => {
    const { createInboundTrunk, deleteTrunk } = await import('./index.js');

    const trunk = await createInboundTrunk({
      name: 'live-test-inbound',
      numbers: ['+15550000000'],
    });
    expect(trunk.sipTrunkId).toBeTruthy();

    await deleteTrunk(trunk.sipTrunkId);
  });

  it(
    'updateOutboundTrunkAddress — updates address on existing trunk',
    { timeout: 30_000 },
    async () => {
      const { createOutboundTrunk, deleteTrunk, getOutboundTrunk, updateOutboundTrunkAddress } =
        await import('./index.js');

      const trunk = await createOutboundTrunk({
        name: 'live-test-update',
        address: 'sip.example.com',
        numbers: ['+15550000000'],
      });
      try {
        const updated = await updateOutboundTrunkAddress(trunk.sipTrunkId, 'sip.updated.com');
        expect(updated.sipTrunkId).toBe(trunk.sipTrunkId);

        const fetched = await getOutboundTrunk(trunk.sipTrunkId);
        expect(fetched).not.toBeNull();
        expect(fetched?.address).toBe('sip.updated.com');
      } finally {
        await deleteTrunk(trunk.sipTrunkId);
      }
    },
  );

  it('createParticipantToken — returns a JWT string', { timeout: 30_000 }, async () => {
    const { createParticipantToken } = await import('./index.js');

    const jwt = await createParticipantToken({
      identity: 'live-test-user',
      roomName: 'live-test-room',
    });

    expect(typeof jwt).toBe('string');
    expect(jwt.length).toBeGreaterThan(0);
    // JWTs have three base64 segments separated by dots
    expect(jwt.split('.').length).toBe(3);
  });

  it('createParticipantToken — with agent dispatch', { timeout: 30_000 }, async () => {
    const { createParticipantToken } = await import('./index.js');

    const jwt = await createParticipantToken({
      identity: 'live-test-user-agent',
      roomName: 'live-test-room',
      agentName: 'test-agent',
      metadata: '{"test":true}',
      ttl: '1h',
    });

    expect(typeof jwt).toBe('string');
    expect(jwt.split('.').length).toBe(3);
  });
});

describe.runIf(IS_LIVE)('LiveKit providers (live)', () => {
  it('createTelnyxTrunks — creates and cleans up trunk pair', { timeout: 30_000 }, async () => {
    const { createTelnyxTrunks } = await import('./providers.js');
    const { deleteTrunk } = await import('./index.js');

    const result = await createTelnyxTrunks({
      name: 'live-test-telnyx',
      numbers: ['+15550000000'],
      authUsername: 'test-user',
      authPassword: 'test-pass',
    });
    try {
      expect(result.inboundTrunkId).toBeTruthy();
      expect(result.outboundTrunkId).toBeTruthy();
    } finally {
      await Promise.all([deleteTrunk(result.inboundTrunkId), deleteTrunk(result.outboundTrunkId)]);
    }
  });

  it('createTwilioTrunks — creates and cleans up trunk pair', { timeout: 30_000 }, async () => {
    const { createTwilioTrunks } = await import('./providers.js');
    const { deleteTrunk } = await import('./index.js');

    const result = await createTwilioTrunks({
      name: 'live-test-twilio',
      numbers: ['+15550000000'],
      authUsername: 'test-user',
      authPassword: 'test-pass',
      address: 'live-test.pstn.twilio.com',
    });
    try {
      expect(result.inboundTrunkId).toBeTruthy();
      expect(result.outboundTrunkId).toBeTruthy();
    } finally {
      await Promise.all([deleteTrunk(result.inboundTrunkId), deleteTrunk(result.outboundTrunkId)]);
    }
  });
});
