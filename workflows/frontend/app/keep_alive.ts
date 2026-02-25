'use client';

import { useEffect, useRef } from 'react';

const KeepAlive = () => {
  // Reference for our timer
  const timerRef = useRef<NodeJS.Timeout | null>(null);

  useEffect(() => {
    // Try to create a background worker
    let worker: Worker | null = null;

    try {
      // Code for a simple worker that pings us every 10 seconds
      const workerCode = `
                let interval = setInterval(() => {
                    self.postMessage('heartbeat');
                }, 10000);
                
                self.onmessage = function(e) {
                    if (e.data === 'stop') {
                        clearInterval(interval);
                        self.close();
                    }
                };
            `;

      // Start the worker
      const blob = new Blob([workerCode], { type: 'application/javascript' });
      worker = new Worker(URL.createObjectURL(blob));

      // When worker pings us, restart our main thread timer
      worker.onmessage = function (e) {
        if (timerRef.current) clearTimeout(timerRef.current);
        timerRef.current = setTimeout(() => {}, 30000);
      };
    } catch (e) {
      // If workers fail, just use a regular timer
      console.error('Worker failed, using fallback', e);

      timerRef.current = setInterval(() => {
        // Just do something to keep JS active
        sessionStorage.setItem('keepAlive', Date.now().toString());
      }, 10000);
    }

    // Clean up when component unmounts
    return () => {
      if (worker) {
        worker.postMessage('stop');
        worker = null;
      }

      if (timerRef.current) {
        clearInterval(timerRef.current);
        timerRef.current = null;
      }
    };
  }, []);

  return null; // Nothing to render
};

export default KeepAlive;
