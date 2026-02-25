import throng from 'throng';
import { createApp } from './app.js';
import { logger } from 'src/logger.js';

const WORKERS: string = process.env.WEB_CONCURRENCY ?? '1';

const start = () => {
  const PORT = process.env.PORT ?? 4000;
  const app = createApp();

  app.listen(PORT);
  logger.info({ port: PORT, workers: WORKERS }, 'server started');
};

process.on('exit', (code) => {
  logger.warn({ code }, 'process exiting');
});

throng({
  workers: WORKERS,
  lifetime: Infinity,
  start,
});
