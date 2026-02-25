import {
  S3Client,
  PutObjectCommand,
  GetObjectCommand,
  DeleteObjectCommand,
  CopyObjectCommand,
  HeadObjectCommand,
  PutBucketLifecycleConfigurationCommand,
  NotFound,
} from '@aws-sdk/client-s3';
import type {
  PutObjectCommandInput,
  CopyObjectCommandInput,
  LifecycleRule,
} from '@aws-sdk/client-s3';
import { getSignedUrl } from '@aws-sdk/s3-request-presigner';
import { createPresignedPost } from '@aws-sdk/s3-presigned-post';
import type { PresignedPostOptions } from '@aws-sdk/s3-presigned-post';
import * as VaultClient from 'src/clients/vault/index.js';
import { logger } from 'src/logger.js';

// -- Singleton --

interface S3SingletonIface {
  client: S3Client;
  region: string;
}

let singleton: S3SingletonIface | null = null;

const getSingleton = async (): Promise<S3SingletonIface> => {
  if (singleton != null) return singleton;
  const region = await VaultClient.getSecret('AWS_DEFAULT_REGION');
  singleton = { client: new S3Client({ region }), region };
  return singleton;
};

const buildUrl = (bucket: string, region: string, key: string): string =>
  `https://${bucket}.s3.${region}.amazonaws.com/${key}`;

// -- Interfaces --

interface PutObjectArgsIface {
  bucket: string;
  key: string;
  body: string | Uint8Array;
  contentType?: string | null;
  kmsKeyId?: string | null;
}

interface GetObjectArgsIface {
  bucket: string;
  key: string;
}

interface DeleteObjectArgsIface {
  bucket: string;
  key: string;
}

interface CopyObjectArgsIface {
  bucket: string;
  sourceKey: string;
  destKey: string;
  contentType?: string | null;
}

interface UploadBytesArgsIface {
  bucket: string;
  key: string;
  data: Uint8Array;
  contentType: string;
}

interface GetPresignedGetUrlArgsIface {
  bucket: string;
  key: string;
  expiresIn?: number;
}

interface CreatePresignedPostArgsIface {
  bucket: string;
  key: string;
  expiresIn?: number;
  contentType?: string | null;
  maxFileSize?: number | null;
}

interface PresignedPostResponseIface {
  url: string;
  fields: Record<string, string>;
}

interface PutBucketLifecycleConfigurationArgsIface {
  bucket: string;
  rules: LifecycleRule[];
}

// -- Exported functions --

export const putObject = async (args: PutObjectArgsIface): Promise<string> => {
  const { client: s3, region } = await getSingleton();

  const body = typeof args.body === 'string' ? Buffer.from(args.body, 'utf-8') : args.body;

  const input: PutObjectCommandInput = {
    Bucket: args.bucket,
    Key: args.key,
    Body: body,
  };

  if (args.contentType != null) {
    input.ContentType = args.contentType;
  }

  if (args.kmsKeyId != null) {
    input.ServerSideEncryption = 'aws:kms';
    input.SSEKMSKeyId = args.kmsKeyId;
  }

  logger.info({ bucket: args.bucket, key: args.key }, 'S3 putObject');
  await s3.send(new PutObjectCommand(input));
  return buildUrl(args.bucket, region, args.key);
};

export const getObject = async (args: GetObjectArgsIface): Promise<Uint8Array> => {
  const { client: s3 } = await getSingleton();

  logger.info({ bucket: args.bucket, key: args.key }, 'S3 getObject');
  const response = await s3.send(new GetObjectCommand({ Bucket: args.bucket, Key: args.key }));

  return response.Body!.transformToByteArray();
};

export const deleteObject = async (args: DeleteObjectArgsIface): Promise<void> => {
  const { client: s3 } = await getSingleton();

  logger.info({ bucket: args.bucket, key: args.key }, 'S3 deleteObject');
  await s3.send(new DeleteObjectCommand({ Bucket: args.bucket, Key: args.key }));
};

export const copyObject = async (args: CopyObjectArgsIface): Promise<string> => {
  const { client: s3, region } = await getSingleton();

  const input: CopyObjectCommandInput = {
    Bucket: args.bucket,
    CopySource: `${args.bucket}/${args.sourceKey.split('/').map(encodeURIComponent).join('/')}`,
    Key: args.destKey,
  };

  if (args.contentType != null) {
    input.ContentType = args.contentType;
    input.MetadataDirective = 'REPLACE';
  }

  logger.info(
    { bucket: args.bucket, sourceKey: args.sourceKey, destKey: args.destKey },
    'S3 copyObject',
  );
  await s3.send(new CopyObjectCommand(input));
  return buildUrl(args.bucket, region, args.destKey);
};

export const uploadBytes = async (args: UploadBytesArgsIface): Promise<string> => {
  const { client: s3, region } = await getSingleton();

  logger.info(
    { bucket: args.bucket, key: args.key, contentType: args.contentType },
    'S3 uploadBytes',
  );
  await s3.send(
    new PutObjectCommand({
      Bucket: args.bucket,
      Key: args.key,
      Body: args.data,
      ContentType: args.contentType,
      ServerSideEncryption: 'AES256',
    }),
  );

  return buildUrl(args.bucket, region, args.key);
};

export const getPresignedGetUrl = async (
  args: GetPresignedGetUrlArgsIface,
): Promise<string | null> => {
  const { client: s3 } = await getSingleton();
  const expiresIn = args.expiresIn ?? 3600;

  // Verify object exists before signing — only treat NotFound as "missing",
  // let auth errors / outages propagate so callers can handle them.
  // Uses err.name check instead of instanceof because HeadObject returns no
  // response body, so the SDK can't always deserialize a proper NotFound class.
  // See: https://github.com/aws/aws-sdk-js-v3/issues/1596
  try {
    await s3.send(new HeadObjectCommand({ Bucket: args.bucket, Key: args.key }));
  } catch (err) {
    if (err instanceof NotFound || (err instanceof Error && err.name === 'NotFound')) {
      logger.warn({ bucket: args.bucket, key: args.key }, 'S3 object not found for presigning');
      return null;
    }
    throw err;
  }

  const url = await getSignedUrl(s3, new GetObjectCommand({ Bucket: args.bucket, Key: args.key }), {
    expiresIn,
  });

  return url;
};

export const createPresignedPostUrl = async (
  args: CreatePresignedPostArgsIface,
): Promise<PresignedPostResponseIface> => {
  const { client: s3 } = await getSingleton();
  const expiresIn = args.expiresIn ?? 600;

  type PresignedPostCondition = NonNullable<PresignedPostOptions['Conditions']>[number];
  const conditions: PresignedPostCondition[] = [{ 'Access-Control-Allow-Origin': '*' }];

  if (args.maxFileSize != null) {
    conditions.push(['content-length-range', 0, args.maxFileSize]);
  }

  if (args.contentType != null) {
    conditions.push({ 'Content-Type': args.contentType });
  }

  logger.info({ bucket: args.bucket, key: args.key }, 'S3 createPresignedPost');
  const { url, fields } = await createPresignedPost(s3, {
    Bucket: args.bucket,
    Key: args.key,
    Conditions: conditions,
    Expires: expiresIn,
  });

  const postFields: Record<string, string> = { ...fields, 'Access-Control-Allow-Origin': '*' };
  if (args.contentType != null) {
    postFields['Content-Type'] = args.contentType;
  }

  return { url, fields: postFields };
};

export const putBucketLifecycleConfiguration = async (
  args: PutBucketLifecycleConfigurationArgsIface,
): Promise<void> => {
  const { client: s3 } = await getSingleton();

  logger.info(
    { bucket: args.bucket, ruleCount: args.rules.length },
    'S3 putBucketLifecycleConfiguration',
  );
  await s3.send(
    new PutBucketLifecycleConfigurationCommand({
      Bucket: args.bucket,
      LifecycleConfiguration: { Rules: args.rules },
    }),
  );
};

// -- Type re-exports --

export type {
  PutObjectArgsIface,
  GetObjectArgsIface,
  DeleteObjectArgsIface,
  CopyObjectArgsIface,
  UploadBytesArgsIface,
  GetPresignedGetUrlArgsIface,
  CreatePresignedPostArgsIface,
  PresignedPostResponseIface,
  PutBucketLifecycleConfigurationArgsIface,
};
