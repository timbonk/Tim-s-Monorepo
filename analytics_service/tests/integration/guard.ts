if (process.env.INTEGRATION_TEST !== 'true') {
  throw new Error('Integration tests require INTEGRATION_TEST=true.\nRun: yarn test:integration');
}
