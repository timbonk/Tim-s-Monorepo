import { describe, it, expect, vi, beforeEach, afterAll } from 'vitest';

const IS_LIVE = process.env.LIVE_CLIENT_TESTS === 'true';

// -- Mocked suite --

describe.skipIf(IS_LIVE)('S3 client (mocked)', () => {
  const mockSend = vi.fn();
  const mockGetSignedUrl = vi.fn();
  const mockCreatePresignedPost = vi.fn();

  beforeEach(() => {
    vi.resetModules();
    vi.resetAllMocks();

    vi.doMock('@aws-sdk/client-s3', () => {
      class MockS3Client {
        send = mockSend;
      }
      class Cmd {
        input: Record<string, unknown>;
        constructor(input: Record<string, unknown>) {
          this.input = input;
        }
      }
      class MockNotFound extends Error {
        override name = 'NotFound';
      }
      return {
        S3Client: MockS3Client,
        PutObjectCommand: class extends Cmd {},
        GetObjectCommand: class extends Cmd {},
        DeleteObjectCommand: class extends Cmd {},
        CopyObjectCommand: class extends Cmd {},
        HeadObjectCommand: class extends Cmd {},
        PutBucketLifecycleConfigurationCommand: class extends Cmd {},
        NotFound: MockNotFound,
      };
    });

    vi.doMock('@aws-sdk/s3-request-presigner', () => ({
      getSignedUrl: mockGetSignedUrl,
    }));

    vi.doMock('@aws-sdk/s3-presigned-post', () => ({
      createPresignedPost: mockCreatePresignedPost,
    }));

    vi.doMock('src/clients/vault/index.js', () => ({
      getSecret: vi.fn().mockResolvedValue('us-east-1'),
    }));

    vi.doMock('src/logger.js', () => ({
      logger: { info: vi.fn(), warn: vi.fn(), error: vi.fn() },
    }));
  });

  // -- putObject --

  describe('putObject', () => {
    it('uploads string body and returns S3 URL', async () => {
      mockSend.mockResolvedValueOnce({});

      const { putObject } = await import('./s3.js');
      const url = await putObject({ bucket: 'my-bucket', key: 'docs/file.txt', body: 'hello' });

      expect(url).toBe('https://my-bucket.s3.us-east-1.amazonaws.com/docs/file.txt');
      expect(mockSend).toHaveBeenCalledTimes(1);

      const cmd = mockSend.mock.calls[0]![0];
      expect(cmd.input.Bucket).toBe('my-bucket');
      expect(cmd.input.Key).toBe('docs/file.txt');
      expect(Buffer.from(cmd.input.Body).toString()).toBe('hello');
    });

    it('sets ContentType when provided', async () => {
      mockSend.mockResolvedValueOnce({});

      const { putObject } = await import('./s3.js');
      await putObject({
        bucket: 'b',
        key: 'k',
        body: '{}',
        contentType: 'application/json',
      });

      const cmd = mockSend.mock.calls[0]![0];
      expect(cmd.input.ContentType).toBe('application/json');
    });

    it('sets KMS encryption when kmsKeyId provided', async () => {
      mockSend.mockResolvedValueOnce({});

      const { putObject } = await import('./s3.js');
      await putObject({
        bucket: 'b',
        key: 'k',
        body: 'data',
        kmsKeyId: 'arn:aws:kms:us-east-1:123:key/abc',
      });

      const cmd = mockSend.mock.calls[0]![0];
      expect(cmd.input.ServerSideEncryption).toBe('aws:kms');
      expect(cmd.input.SSEKMSKeyId).toBe('arn:aws:kms:us-east-1:123:key/abc');
    });

    it('SDK error propagates', async () => {
      mockSend.mockRejectedValueOnce(new Error('AccessDenied'));

      const { putObject } = await import('./s3.js');
      await expect(putObject({ bucket: 'b', key: 'k', body: 'x' })).rejects.toThrow('AccessDenied');
    });
  });

  // -- getObject --

  describe('getObject', () => {
    it('returns object bytes', async () => {
      const bytes = new Uint8Array([1, 2, 3]);
      mockSend.mockResolvedValueOnce({
        Body: { transformToByteArray: () => Promise.resolve(bytes) },
      });

      const { getObject } = await import('./s3.js');
      const result = await getObject({ bucket: 'b', key: 'k' });

      expect(result).toEqual(bytes);
      expect(mockSend).toHaveBeenCalledTimes(1);
    });

    it('SDK error propagates', async () => {
      mockSend.mockRejectedValueOnce(new Error('NoSuchKey'));

      const { getObject } = await import('./s3.js');
      await expect(getObject({ bucket: 'b', key: 'k' })).rejects.toThrow('NoSuchKey');
    });
  });

  // -- deleteObject --

  describe('deleteObject', () => {
    it('sends delete command', async () => {
      mockSend.mockResolvedValueOnce({});

      const { deleteObject } = await import('./s3.js');
      await deleteObject({ bucket: 'b', key: 'k' });

      expect(mockSend).toHaveBeenCalledTimes(1);
      const cmd = mockSend.mock.calls[0]![0];
      expect(cmd.input.Bucket).toBe('b');
      expect(cmd.input.Key).toBe('k');
    });
  });

  // -- copyObject --

  describe('copyObject', () => {
    it('copies and returns destination URL', async () => {
      mockSend.mockResolvedValueOnce({});

      const { copyObject } = await import('./s3.js');
      const url = await copyObject({ bucket: 'b', sourceKey: 'a.txt', destKey: 'b.txt' });

      expect(url).toBe('https://b.s3.us-east-1.amazonaws.com/b.txt');
      const cmd = mockSend.mock.calls[0]![0];
      expect(cmd.input.CopySource).toBe('b/a.txt'); // no encoding needed for simple keys
      expect(cmd.input.Key).toBe('b.txt');
    });

    it('sets ContentType and MetadataDirective when contentType provided', async () => {
      mockSend.mockResolvedValueOnce({});

      const { copyObject } = await import('./s3.js');
      await copyObject({
        bucket: 'b',
        sourceKey: 'a.txt',
        destKey: 'b.txt',
        contentType: 'text/plain',
      });

      const cmd = mockSend.mock.calls[0]![0];
      expect(cmd.input.ContentType).toBe('text/plain');
      expect(cmd.input.MetadataDirective).toBe('REPLACE');
    });

    it('omits MetadataDirective when contentType not provided', async () => {
      mockSend.mockResolvedValueOnce({});

      const { copyObject } = await import('./s3.js');
      await copyObject({ bucket: 'b', sourceKey: 'a.txt', destKey: 'b.txt' });

      const cmd = mockSend.mock.calls[0]![0];
      expect(cmd.input.MetadataDirective).toBeUndefined();
    });

    it('URL-encodes source key segments but preserves path separators', async () => {
      mockSend.mockResolvedValueOnce({});

      const { copyObject } = await import('./s3.js');
      await copyObject({ bucket: 'b', sourceKey: 'path/file with spaces.txt', destKey: 'dst.txt' });

      const cmd = mockSend.mock.calls[0]![0];
      expect(cmd.input.CopySource).toBe('b/path/file%20with%20spaces.txt');
    });
  });

  // -- uploadBytes --

  describe('uploadBytes', () => {
    it('uploads with AES256 encryption and returns URL', async () => {
      mockSend.mockResolvedValueOnce({});

      const { uploadBytes } = await import('./s3.js');
      const data = new Uint8Array([10, 20, 30]);
      const url = await uploadBytes({
        bucket: 'b',
        key: 'img/photo.png',
        data,
        contentType: 'image/png',
      });

      expect(url).toBe('https://b.s3.us-east-1.amazonaws.com/img/photo.png');
      const cmd = mockSend.mock.calls[0]![0];
      expect(cmd.input.Body).toBe(data);
      expect(cmd.input.ContentType).toBe('image/png');
      expect(cmd.input.ServerSideEncryption).toBe('AES256');
    });
  });

  // -- getPresignedGetUrl --

  describe('getPresignedGetUrl', () => {
    it('returns presigned URL when object exists', async () => {
      mockSend.mockResolvedValueOnce({}); // HeadObject succeeds
      mockGetSignedUrl.mockResolvedValueOnce('https://signed.example.com/obj?sig=abc');

      const { getPresignedGetUrl } = await import('./s3.js');
      const url = await getPresignedGetUrl({ bucket: 'b', key: 'k' });

      expect(url).toBe('https://signed.example.com/obj?sig=abc');
      expect(mockSend).toHaveBeenCalledTimes(1); // HeadObject
      expect(mockGetSignedUrl).toHaveBeenCalledTimes(1);
    });

    it('returns null when HeadObject throws NotFound instance', async () => {
      const { NotFound: MockNotFound } = await import('@aws-sdk/client-s3');
      mockSend.mockRejectedValueOnce(new MockNotFound({ message: 'not found', $metadata: {} }));

      const { getPresignedGetUrl } = await import('./s3.js');
      const url = await getPresignedGetUrl({ bucket: 'b', key: 'missing' });

      expect(url).toBeNull();
      expect(mockGetSignedUrl).not.toHaveBeenCalled();
    });

    it('returns null when HeadObject throws error with name "NotFound"', async () => {
      const notFoundErr = new Error('not found');
      notFoundErr.name = 'NotFound';
      mockSend.mockRejectedValueOnce(notFoundErr);

      const { getPresignedGetUrl } = await import('./s3.js');
      const url = await getPresignedGetUrl({ bucket: 'b', key: 'missing' });

      expect(url).toBeNull();
      expect(mockGetSignedUrl).not.toHaveBeenCalled();
    });

    it('rethrows non-NotFound errors from HeadObject', async () => {
      mockSend.mockRejectedValueOnce(new Error('AccessDenied'));

      const { getPresignedGetUrl } = await import('./s3.js');
      await expect(getPresignedGetUrl({ bucket: 'b', key: 'k' })).rejects.toThrow('AccessDenied');
      expect(mockGetSignedUrl).not.toHaveBeenCalled();
    });

    it('uses default 3600s expiry', async () => {
      mockSend.mockResolvedValueOnce({});
      mockGetSignedUrl.mockResolvedValueOnce('https://signed.example.com');

      const { getPresignedGetUrl } = await import('./s3.js');
      await getPresignedGetUrl({ bucket: 'b', key: 'k' });

      const options = mockGetSignedUrl.mock.calls[0]![2];
      expect(options.expiresIn).toBe(3600);
    });

    it('respects custom expiresIn', async () => {
      mockSend.mockResolvedValueOnce({});
      mockGetSignedUrl.mockResolvedValueOnce('https://signed.example.com');

      const { getPresignedGetUrl } = await import('./s3.js');
      await getPresignedGetUrl({ bucket: 'b', key: 'k', expiresIn: 900 });

      const options = mockGetSignedUrl.mock.calls[0]![2];
      expect(options.expiresIn).toBe(900);
    });
  });

  // -- createPresignedPostUrl --

  describe('createPresignedPostUrl', () => {
    it('returns URL and fields with CORS header', async () => {
      mockCreatePresignedPost.mockResolvedValueOnce({
        url: 'https://b.s3.amazonaws.com',
        fields: { key: 'k', policy: 'abc' },
      });

      const { createPresignedPostUrl } = await import('./s3.js');
      const result = await createPresignedPostUrl({ bucket: 'b', key: 'k' });

      expect(result.url).toBe('https://b.s3.amazonaws.com');
      expect(result.fields['Access-Control-Allow-Origin']).toBe('*');
      expect(result.fields.key).toBe('k');
    });

    it('includes Content-Type in fields when provided', async () => {
      mockCreatePresignedPost.mockResolvedValueOnce({
        url: 'https://b.s3.amazonaws.com',
        fields: { key: 'k' },
      });

      const { createPresignedPostUrl } = await import('./s3.js');
      const result = await createPresignedPostUrl({
        bucket: 'b',
        key: 'k',
        contentType: 'image/png',
      });

      expect(result.fields['Content-Type']).toBe('image/png');
    });

    it('passes maxFileSize and contentType as conditions', async () => {
      mockCreatePresignedPost.mockResolvedValueOnce({
        url: 'https://b.s3.amazonaws.com',
        fields: {},
      });

      const { createPresignedPostUrl } = await import('./s3.js');
      await createPresignedPostUrl({
        bucket: 'b',
        key: 'k',
        contentType: 'application/pdf',
        maxFileSize: 10_000_000,
      });

      const callArgs = mockCreatePresignedPost.mock.calls[0]![1];
      expect(callArgs.Conditions).toEqual([
        { 'Access-Control-Allow-Origin': '*' },
        ['content-length-range', 0, 10_000_000],
        { 'Content-Type': 'application/pdf' },
      ]);
    });

    it('uses default 600s expiry', async () => {
      mockCreatePresignedPost.mockResolvedValueOnce({
        url: 'https://b.s3.amazonaws.com',
        fields: {},
      });

      const { createPresignedPostUrl } = await import('./s3.js');
      await createPresignedPostUrl({ bucket: 'b', key: 'k' });

      const callArgs = mockCreatePresignedPost.mock.calls[0]![1];
      expect(callArgs.Expires).toBe(600);
    });
  });

  // -- putBucketLifecycleConfiguration --

  describe('putBucketLifecycleConfiguration', () => {
    it('sends lifecycle configuration command', async () => {
      mockSend.mockResolvedValueOnce({});

      const { putBucketLifecycleConfiguration } = await import('./s3.js');
      await putBucketLifecycleConfiguration({
        bucket: 'b',
        rules: [{ ID: 'expire-old', Status: 'Enabled', Expiration: { Days: 30 } }],
      });

      expect(mockSend).toHaveBeenCalledTimes(1);
      const cmd = mockSend.mock.calls[0]![0];
      expect(cmd.input.Bucket).toBe('b');
      expect(cmd.input.LifecycleConfiguration.Rules).toHaveLength(1);
      expect(cmd.input.LifecycleConfiguration.Rules[0].ID).toBe('expire-old');
    });
  });

  // -- Singleton behavior --

  describe('singleton', () => {
    it('reuses the same client across calls', async () => {
      mockSend.mockResolvedValue({
        Body: { transformToByteArray: () => Promise.resolve(new Uint8Array()) },
      });

      const { getObject } = await import('./s3.js');
      await getObject({ bucket: 'b', key: 'a' });
      await getObject({ bucket: 'b', key: 'b' });

      // Vault getSecret should only be called once for region
      const VaultClient = await import('src/clients/vault/index.js');
      expect(VaultClient.getSecret).toHaveBeenCalledTimes(1);
    });
  });
});

// -- Live suite --

describe.runIf(IS_LIVE)('S3 client (live)', () => {
  const TEST_BUCKET = 'gigaml-kb-data';
  const ENV = process.env.ENV ?? 'local';
  const TEST_PREFIX = `node-service-tests/${ENV}/${Date.now()}`;

  const uniqueKey = (name: string): string => `${TEST_PREFIX}/${name}`;

  // Clean up all test objects after the suite
  const keysToClean: string[] = [];

  afterAll(async () => {
    const { deleteObject } = await import('./s3.js');
    await Promise.allSettled(keysToClean.map((key) => deleteObject({ bucket: TEST_BUCKET, key })));
  });

  it('putObject + getObject round-trip — string body', { timeout: 30_000 }, async () => {
    const { putObject, getObject } = await import('./s3.js');
    const key = uniqueKey('round-trip.txt');
    keysToClean.push(key);

    const url = await putObject({
      bucket: TEST_BUCKET,
      key,
      body: 'hello from live test',
      contentType: 'text/plain',
    });

    expect(url).toContain(TEST_BUCKET);
    expect(url).toContain(key);

    const data = await getObject({ bucket: TEST_BUCKET, key });
    const text = Buffer.from(data).toString('utf-8');
    expect(text).toBe('hello from live test');
  });

  it('putObject + getObject round-trip — binary body', { timeout: 30_000 }, async () => {
    const { putObject, getObject } = await import('./s3.js');
    const key = uniqueKey('round-trip.bin');
    keysToClean.push(key);

    const binary = new Uint8Array([0x00, 0xff, 0x42, 0x13]);
    await putObject({
      bucket: TEST_BUCKET,
      key,
      body: binary,
      contentType: 'application/octet-stream',
    });

    const data = await getObject({ bucket: TEST_BUCKET, key });
    expect(data).toEqual(binary);
  });

  it('uploadBytes + getObject round-trip', { timeout: 30_000 }, async () => {
    const { uploadBytes, getObject } = await import('./s3.js');
    const key = uniqueKey('bytes.bin');
    keysToClean.push(key);

    const payload = new Uint8Array([0xde, 0xad, 0xbe, 0xef]);
    const url = await uploadBytes({
      bucket: TEST_BUCKET,
      key,
      data: payload,
      contentType: 'application/octet-stream',
    });

    expect(url).toContain(key);

    const data = await getObject({ bucket: TEST_BUCKET, key });
    expect(data).toEqual(payload);
  });

  it('copyObject — without contentType', { timeout: 30_000 }, async () => {
    const { putObject, copyObject, getObject } = await import('./s3.js');
    const srcKey = uniqueKey('copy-src.txt');
    const dstKey = uniqueKey('copy-dst.txt');
    keysToClean.push(srcKey, dstKey);

    await putObject({ bucket: TEST_BUCKET, key: srcKey, body: 'copy me' });
    const url = await copyObject({ bucket: TEST_BUCKET, sourceKey: srcKey, destKey: dstKey });

    expect(url).toContain(dstKey);

    const data = await getObject({ bucket: TEST_BUCKET, key: dstKey });
    expect(Buffer.from(data).toString('utf-8')).toBe('copy me');
  });

  it('copyObject — with contentType override', { timeout: 30_000 }, async () => {
    const { putObject, copyObject, getObject } = await import('./s3.js');
    const srcKey = uniqueKey('copy-ct-src.json');
    const dstKey = uniqueKey('copy-ct-dst.json');
    keysToClean.push(srcKey, dstKey);

    await putObject({
      bucket: TEST_BUCKET,
      key: srcKey,
      body: '{"a":1}',
      contentType: 'application/json',
    });
    await copyObject({
      bucket: TEST_BUCKET,
      sourceKey: srcKey,
      destKey: dstKey,
      contentType: 'application/json',
    });

    const data = await getObject({ bucket: TEST_BUCKET, key: dstKey });
    expect(Buffer.from(data).toString('utf-8')).toBe('{"a":1}');
  });

  it('copyObject — nested path with multiple segments', { timeout: 30_000 }, async () => {
    const { putObject, copyObject, getObject } = await import('./s3.js');
    const srcKey = uniqueKey('deep/nested/path/src.txt');
    const dstKey = uniqueKey('deep/nested/path/dst.txt');
    keysToClean.push(srcKey, dstKey);

    await putObject({ bucket: TEST_BUCKET, key: srcKey, body: 'nested copy' });
    const url = await copyObject({ bucket: TEST_BUCKET, sourceKey: srcKey, destKey: dstKey });

    expect(url).toContain(dstKey);

    const data = await getObject({ bucket: TEST_BUCKET, key: dstKey });
    expect(Buffer.from(data).toString('utf-8')).toBe('nested copy');
  });

  it('deleteObject', { timeout: 30_000 }, async () => {
    const { putObject, deleteObject, getObject } = await import('./s3.js');
    const key = uniqueKey('to-delete.txt');

    await putObject({ bucket: TEST_BUCKET, key, body: 'temp' });
    await deleteObject({ bucket: TEST_BUCKET, key });

    await expect(getObject({ bucket: TEST_BUCKET, key })).rejects.toThrow();
  });

  it('getPresignedGetUrl — e2e: upload, sign, fetch, verify', { timeout: 30_000 }, async () => {
    const { putObject, getPresignedGetUrl } = await import('./s3.js');
    const key = uniqueKey('presigned-get.txt');
    keysToClean.push(key);

    const content = 'presigned url test content';
    await putObject({ bucket: TEST_BUCKET, key, body: content, contentType: 'text/plain' });

    const signedUrl = await getPresignedGetUrl({ bucket: TEST_BUCKET, key });
    expect(signedUrl).not.toBeNull();

    const response = await fetch(signedUrl!);
    expect(response.ok).toBe(true);
    const fetched = await response.text();
    expect(fetched).toBe(content);
  });

  it('getPresignedGetUrl — custom expiresIn', { timeout: 30_000 }, async () => {
    const { putObject, getPresignedGetUrl } = await import('./s3.js');
    const key = uniqueKey('presigned-custom-ttl.txt');
    keysToClean.push(key);

    await putObject({ bucket: TEST_BUCKET, key, body: 'short ttl' });

    const signedUrl = await getPresignedGetUrl({ bucket: TEST_BUCKET, key, expiresIn: 60 });
    expect(signedUrl).not.toBeNull();

    // URL should still work within the 60s window
    const response = await fetch(signedUrl!);
    expect(response.ok).toBe(true);
  });

  it('getPresignedGetUrl — returns null for nonexistent key', { timeout: 30_000 }, async () => {
    const { getPresignedGetUrl } = await import('./s3.js');
    const url = await getPresignedGetUrl({
      bucket: TEST_BUCKET,
      key: uniqueKey('does-not-exist-' + Math.random()),
    });
    expect(url).toBeNull();
  });

  it(
    'createPresignedPostUrl — e2e: generate post URL, upload via POST, verify',
    { timeout: 30_000 },
    async () => {
      const { createPresignedPostUrl, getObject } = await import('./s3.js');
      const key = uniqueKey('presigned-post.txt');
      keysToClean.push(key);

      const { url, fields } = await createPresignedPostUrl({
        bucket: TEST_BUCKET,
        key,
        contentType: 'text/plain',
        maxFileSize: 1_000_000,
      });

      expect(url).toContain(TEST_BUCKET);

      // Upload via presigned POST using FormData
      const formData = new FormData();
      for (const [k, v] of Object.entries(fields)) {
        formData.append(k, v);
      }
      formData.append('file', new Blob(['post upload test'], { type: 'text/plain' }));

      const postResponse = await fetch(url, { method: 'POST', body: formData });
      expect(postResponse.status).toBeGreaterThanOrEqual(200);
      expect(postResponse.status).toBeLessThan(300);

      // Verify the object was uploaded
      const data = await getObject({ bucket: TEST_BUCKET, key });
      expect(Buffer.from(data).toString('utf-8')).toBe('post upload test');
    },
  );
});
