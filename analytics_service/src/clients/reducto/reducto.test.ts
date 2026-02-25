import { PDFDocument, StandardFonts } from 'pdf-lib';
import { describe, it, expect, vi, beforeEach } from 'vitest';

const IS_LIVE = process.env.LIVE_CLIENT_TESTS === 'true';

// -- Minimal valid PDF with "Hello World" text (~280 bytes) --
const MINIMAL_PDF_BYTES = new TextEncoder().encode(
  [
    '%PDF-1.0',
    '1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj',
    '2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj',
    '3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj',
    '4 0 obj<</Length 44>>stream',
    'BT /F1 24 Tf 100 700 Td (Hello World) Tj ET',
    'endstream endobj',
    '5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj',
    'xref',
    '0 6',
    '0000000000 65535 f ',
    '0000000009 00000 n ',
    '0000000058 00000 n ',
    '0000000115 00000 n ',
    '0000000266 00000 n ',
    '0000000360 00000 n ',
    'trailer<</Size 6/Root 1 0 R>>',
    'startxref',
    '430',
    '%%EOF',
  ].join('\n'),
);

const TEST_FILE = {
  name: 'test.pdf',
  buffer: MINIMAL_PDF_BYTES,
  extension: 'pdf',
};

const MULTI_PAGE_CONTENT = [
  {
    title: 'Chapter 1: Introduction to Document Processing',
    paragraphs: [
      'Modern document processing systems must handle a wide variety of file formats and content types. From scanned invoices to multi-page contracts, the ability to extract structured text from unstructured documents is critical for automation workflows. This chapter provides an overview of the key concepts and challenges involved in building reliable document parsing pipelines.',
      'Optical character recognition has improved dramatically in recent years thanks to advances in deep learning. However, OCR alone is not sufficient for high-quality document extraction. Layout analysis, table detection, and figure recognition are equally important components that must work together to produce accurate results. The interaction between these components determines the overall quality of the extracted content.',
      'When processing large documents, chunking becomes essential. Rather than returning the entire document as a single block of text, modern APIs split the content into semantically meaningful segments. These segments preserve the logical structure of the original document while keeping each piece at a manageable size for downstream processing tasks such as embedding and retrieval.',
    ],
  },
  {
    title: 'Chapter 2: System Architecture and Design',
    paragraphs: [
      'The analytics service communicates with several external APIs to fulfill its document processing responsibilities. The Reducto client handles document parsing, converting uploaded files into structured markdown output. Each external client follows a consistent implementation pattern that emphasizes type safety, structured logging, and robust error handling.',
      'Authentication credentials are retrieved from a centralized vault service at runtime rather than being stored in environment variables. This approach provides better security through automatic rotation and audit logging while maintaining a simple interface for client code. The vault client itself is one of the simplest implementations in the service, exposing a single getSecret function.',
      'Response validation is performed using Zod schemas that define the expected shape of each API response. When an external API returns data that does not match the expected schema, the Zod parser throws a detailed error that identifies exactly which fields are missing or malformed. This catches API contract changes at runtime before they can cause silent data corruption downstream.',
    ],
  },
  {
    title: 'Chapter 3: The Document Parsing Pipeline',
    paragraphs: [
      'When a document is submitted for processing, the pipeline executes in two phases. First, the raw file bytes are uploaded to the Reducto upload endpoint, which returns a file identifier. Second, this identifier is passed to the parse endpoint along with formatting options such as table output format. The two-phase approach allows Reducto to optimize storage and processing independently.',
      'The parse endpoint returns results in one of two formats depending on document size. For smaller documents under approximately six megabytes, the full result is returned inline with chunks embedded directly in the response body. For larger documents, the response contains a presigned URL that points to the complete result stored in cloud storage. The client handles both formats transparently through a recursive resolution function.',
      'Each chunk in the parse response contains a content field with the extracted text in markdown format. The chunks are ordered sequentially and collectively represent the entire document content. The client joins these chunks with double newline separators to produce a single coherent markdown string that preserves the original document structure and formatting.',
    ],
  },
  {
    title: 'Chapter 4: Testing and Quality Assurance',
    paragraphs: [
      'A comprehensive testing strategy for document processing clients requires both unit tests with mocked HTTP responses and integration tests against the live API. Mocked tests verify error handling paths including HTTP failures, invalid JSON responses, and schema validation failures. These tests run quickly and deterministically without requiring API credentials or network access.',
      'Live integration tests confirm that the end-to-end pipeline produces expected output when given real documents. These tests are gated behind an environment variable and are typically run as part of a separate continuous integration workflow. The tradeoff is that live tests are slower and may occasionally fail due to transient API issues, but they provide confidence that the client works correctly against the actual service.',
      'This multi-page document specifically exercises the chunk joining behavior which only manifests with documents large enough to exceed the default chunk size threshold. By generating a document with known content across multiple pages, the test can verify that all content is present in the final output and that chunk boundaries do not cause data loss or corruption.',
    ],
  },
  {
    title: 'Chapter 5: Operational Considerations',
    paragraphs: [
      'Production deployments must account for several operational concerns beyond basic functionality. Timeout configuration is critical because document parsing can take significant time for large or complex files. The current client uses a ten-minute timeout for each HTTP request, which provides adequate headroom for most documents while preventing indefinite hangs on pathological inputs.',
      'Logging provides essential visibility into the document processing pipeline. Each stage of the upload and parse flow is logged with structured context including the file name, file identifier, and chunk count. These log entries enable operators to trace individual document processing requests through the system and identify performance bottlenecks or failure patterns.',
      'Error messages include both the HTTP status code and the response body text from failed requests. This level of detail is invaluable for debugging integration issues because it preserves the upstream service error message rather than replacing it with a generic failure description. The same principle applies to JSON parsing failures where the raw response text is included in the error.',
    ],
  },
];

const generateMultiPagePdf = async (): Promise<Uint8Array<ArrayBuffer>> => {
  const doc = await PDFDocument.create();
  const font = await doc.embedFont(StandardFonts.Helvetica);
  const boldFont = await doc.embedFont(StandardFonts.HelveticaBold);

  for (const { title, paragraphs } of MULTI_PAGE_CONTENT) {
    const page = doc.addPage([612, 792]);
    let y = 720;

    page.drawText(title, { x: 72, y, size: 18, font: boldFont });
    y -= 32;

    for (const paragraph of paragraphs) {
      const words = paragraph.split(' ');
      let line = '';
      for (const word of words) {
        const testLine = line ? `${line} ${word}` : word;
        if (font.widthOfTextAtSize(testLine, 12) > 468) {
          page.drawText(line, { x: 72, y, size: 12, font });
          line = word;
          y -= 16;
        } else {
          line = testLine;
        }
      }
      if (line) {
        page.drawText(line, { x: 72, y, size: 12, font });
        y -= 24;
      }
    }
  }

  return new Uint8Array(await doc.save());
};

// -- Mocked suite --

describe.skipIf(IS_LIVE)('Reducto client (mocked)', () => {
  let fetchSpy: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    vi.resetModules();
    vi.resetAllMocks();

    vi.doMock('src/clients/vault/index.js', () => ({
      getSecret: vi.fn().mockResolvedValue('test-api-key'),
    }));

    vi.doMock('src/logger.js', () => ({
      logger: { info: vi.fn(), warn: vi.fn(), error: vi.fn() },
    }));

    fetchSpy = vi.spyOn(globalThis, 'fetch');
  });

  const mockFetchResponse = (body: string, status = 200): Response =>
    new Response(body, {
      status,
      statusText: status === 200 ? 'OK' : 'Internal Server Error',
      headers: { 'Content-Type': 'application/json' },
    });

  it('happy path — full result with (cont.) headers stripped', async () => {
    fetchSpy
      .mockResolvedValueOnce(
        mockFetchResponse(JSON.stringify({ file_id: 'file-123', presigned_url: null })),
      )
      .mockResolvedValueOnce(
        mockFetchResponse(
          JSON.stringify({
            result: {
              type: 'full',
              chunks: [
                { content: '## Introduction\n\nFirst chunk' },
                { content: '## Introduction (cont.)\n\nSecond chunk' },
                { content: '## Conclusion\n\nThird chunk' },
              ],
            },
          }),
        ),
      );

    const { getMarkdown } = await import('./index.js');
    const markdown = await getMarkdown(TEST_FILE);

    expect(markdown).toBe(
      '## Introduction\n\nFirst chunk\n\nSecond chunk\n\n## Conclusion\n\nThird chunk',
    );
  });

  it('(cont.) in body text is preserved', async () => {
    fetchSpy
      .mockResolvedValueOnce(
        mockFetchResponse(JSON.stringify({ file_id: 'file-body-cont', presigned_url: null })),
      )
      .mockResolvedValueOnce(
        mockFetchResponse(
          JSON.stringify({
            result: {
              type: 'full',
              chunks: [{ content: '## Title\n\nSee next page (cont.) for details' }],
            },
          }),
        ),
      );

    const { getMarkdown } = await import('./index.js');
    const markdown = await getMarkdown(TEST_FILE);

    expect(markdown).toBe('## Title\n\nSee next page (cont.) for details');
  });

  it('url result path — follows presigned URL', async () => {
    fetchSpy
      .mockResolvedValueOnce(mockFetchResponse(JSON.stringify({ file_id: 'file-456' })))
      .mockResolvedValueOnce(
        mockFetchResponse(
          JSON.stringify({
            result: {
              type: 'url',
              url: 'https://presigned.example.com/result.json',
              result_id: 'res-1',
            },
          }),
        ),
      )
      .mockResolvedValueOnce(
        mockFetchResponse(
          JSON.stringify({
            type: 'full',
            chunks: [{ content: 'Resolved content' }],
          }),
        ),
      );

    const { getMarkdown } = await import('./index.js');
    const markdown = await getMarkdown(TEST_FILE);

    expect(markdown).toBe('Resolved content');
    expect(fetchSpy).toHaveBeenCalledTimes(3);
    expect(fetchSpy.mock.calls[2][0]).toBe('https://presigned.example.com/result.json');
  });

  it('upload HTTP error — includes status and body', async () => {
    fetchSpy.mockResolvedValueOnce(mockFetchResponse('upload server error', 500));

    const { getMarkdown } = await import('./index.js');
    await expect(getMarkdown(TEST_FILE)).rejects.toThrow(
      'Reducto upload failed (500): upload server error',
    );
  });

  it('parse HTTP error — includes status and body', async () => {
    fetchSpy
      .mockResolvedValueOnce(mockFetchResponse(JSON.stringify({ file_id: 'file-err' })))
      .mockResolvedValueOnce(mockFetchResponse('parse server error', 500));

    const { getMarkdown } = await import('./index.js');
    await expect(getMarkdown(TEST_FILE)).rejects.toThrow(/Reducto parse failed \(500\)/);
  });

  it('upload invalid JSON — error includes raw body', async () => {
    fetchSpy.mockResolvedValueOnce(mockFetchResponse('not json {{{'));

    const { getMarkdown } = await import('./index.js');
    await expect(getMarkdown(TEST_FILE)).rejects.toThrow(/Reducto upload returned invalid JSON/);
  });

  it('parse invalid JSON — error includes raw body', async () => {
    fetchSpy
      .mockResolvedValueOnce(mockFetchResponse(JSON.stringify({ file_id: 'file-bad' })))
      .mockResolvedValueOnce(mockFetchResponse('<<< not json >>>'));

    const { getMarkdown } = await import('./index.js');
    await expect(getMarkdown(TEST_FILE)).rejects.toThrow(/Reducto parse returned invalid JSON/);
  });

  it('upload Zod validation failure — missing file_id', async () => {
    fetchSpy.mockResolvedValueOnce(mockFetchResponse(JSON.stringify({ wrong_field: 'oops' })));

    const { getMarkdown } = await import('./index.js');
    await expect(getMarkdown(TEST_FILE)).rejects.toThrow();
  });

  it('parse Zod validation failure — wrong shape', async () => {
    fetchSpy
      .mockResolvedValueOnce(mockFetchResponse(JSON.stringify({ file_id: 'file-zod' })))
      .mockResolvedValueOnce(
        mockFetchResponse(JSON.stringify({ result: { type: 'full', no_chunks: true } })),
      );

    const { getMarkdown } = await import('./index.js');
    await expect(getMarkdown(TEST_FILE)).rejects.toThrow();
  });
});

// -- Live suite --

describe.runIf(IS_LIVE)('Reducto client (live)', () => {
  it('round-trip — upload minimal PDF and get markdown back', { timeout: 120_000 }, async () => {
    const { getMarkdown } = await import('./index.js');
    const markdown = await getMarkdown(TEST_FILE);

    expect(markdown).toBe('## Hello World');
  });

  it(
    'multi-page PDF — produces multiple chunks that are joined correctly',
    { timeout: 120_000 },
    async () => {
      const pdfBytes = await generateMultiPagePdf();
      const multiPageFile = {
        name: 'multi-page-test.pdf',
        buffer: pdfBytes,
        extension: 'pdf',
      };

      const { getMarkdown } = await import('./index.js');
      const markdown = await getMarkdown(multiPageFile, { chunkSize: 500 });

      // Every chapter title should be present in the joined output
      for (const { title } of MULTI_PAGE_CONTENT) {
        expect(markdown).toContain(title);
      }

      // Spot-check body content from different pages
      expect(markdown).toContain('Optical character recognition');
      expect(markdown).toContain('Zod schemas');
      expect(markdown).toContain('recursive resolution function');
      expect(markdown).toContain('chunk joining behavior');
      expect(markdown).toContain('Timeout configuration');

      // (cont.) prefixes should not appear in the final output
      expect(markdown).not.toContain('(cont.)');

      // Multiple chunks should have been joined with double newlines
      expect(markdown.split('\n\n').length).toBeGreaterThan(1);
    },
  );
});
