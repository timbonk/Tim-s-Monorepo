#!/usr/bin/env node

import fs from 'node:fs';
import path from 'node:path';

const cwd = process.cwd();
const packagesRoot = path.resolve(cwd, 'packages');
const args = process.argv.slice(2);
const dryRun = args.includes('--dry-run');
const nameArg = args.find((arg) => arg !== '--dry-run');

if (!nameArg) {
  console.error('Usage: pnpm create:package <path-or-name> [--dry-run]');
  process.exit(1);
}

const normalizedInput = nameArg.replace(/^packages\//, '').replace(/\/+$/, '');

if (!normalizedInput || normalizedInput.includes('..') || path.isAbsolute(normalizedInput)) {
  console.error('Invalid name. Provide a relative path/name inside the packages folder.');
  process.exit(1);
}

const targetDir = path.resolve(packagesRoot, normalizedInput);

if (targetDir !== packagesRoot && !targetDir.startsWith(`${packagesRoot}${path.sep}`)) {
  console.error('Target must be inside the packages folder.');
  process.exit(1);
}

const fileBaseName = path.basename(targetDir);

const toPascalCase = (value) => {
  const words = value.match(/[a-zA-Z0-9]+/g) ?? [];
  return words.map((word) => word.charAt(0).toUpperCase() + word.slice(1)).join('');
};

const componentName = toPascalCase(fileBaseName) || 'Component';

const files = new Map([
  [
    `index.tsx`,
    `export * from './${fileBaseName}';
`,
  ],
  [
    `${fileBaseName}.tsx`,
    `import React from 'react';

import * as styles from './${fileBaseName}.css';
import type { ${componentName}Variant } from './${fileBaseName}.tokens';

export type ${componentName}Props = {
  children?: React.ReactNode;
  variant?: ${componentName}Variant;
};

export const ${componentName} = ({ children = '${componentName}' }: ${componentName}Props) => {
  return <div className={styles.root}>{children}</div>;
};
`,
  ],
  [
    `${fileBaseName}.stories.tsx`,
    `import type { Meta, StoryObj } from '@storybook/react-vite';

import { ${componentName} } from './${fileBaseName}';

const meta = {
  title: 'UI/${componentName}',
  component: ${componentName},
} satisfies Meta<typeof ${componentName}>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {};
`,
  ],
  [
    `${fileBaseName}.css.ts`,
    `import { style } from '@/packages/styles/style.css';
import { tokens } from '@/packages/styles/tokens.css';

export const root = style({
  color: tokens.colors.base12,
});
`,
  ],
  [
    `${fileBaseName}.tokens.ts`,
    `export type ${componentName}Variant = 'default';
`,
  ],
]);

if (dryRun) {
  const folderExists = fs.existsSync(targetDir);
  console.log(
    `${folderExists ? 'Would use existing folder' : 'Would create folder'}: ${path.relative(cwd, targetDir)}`,
  );
  for (const [fileName] of files) {
    const filePath = path.join(targetDir, fileName);
    if (!folderExists || !fs.existsSync(filePath)) {
      console.log(`- create ${fileName}`);
      continue;
    }
    const stat = fs.statSync(filePath);
    if (stat.size === 0) {
      console.log(`- bootstrap empty ${fileName}`);
    } else {
      console.log(`- skip existing ${fileName}`);
    }
  }
  process.exit(0);
}

const folderExists = fs.existsSync(targetDir);
fs.mkdirSync(targetDir, { recursive: true });

const createdFiles = [];
const bootstrappedFiles = [];
const skippedFiles = [];

for (const [fileName, content] of files) {
  const filePath = path.join(targetDir, fileName);
  if (!fs.existsSync(filePath)) {
    fs.writeFileSync(filePath, content, 'utf8');
    createdFiles.push(fileName);
    continue;
  }

  const stat = fs.statSync(filePath);
  if (stat.size === 0) {
    fs.writeFileSync(filePath, content, 'utf8');
    bootstrappedFiles.push(fileName);
    continue;
  }

  skippedFiles.push(fileName);
}

console.log(
  `${folderExists ? 'Using existing folder' : 'Created folder'}: ${path.relative(cwd, targetDir)}`,
);

for (const fileName of createdFiles) {
  console.log(`- created ${fileName}`);
}

for (const fileName of bootstrappedFiles) {
  console.log(`- bootstrapped ${fileName}`);
}

for (const fileName of skippedFiles) {
  console.log(`- skipped existing ${fileName}`);
}
