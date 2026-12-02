import { useEffect, useRef } from 'react';

/**
 * Polls an async callback every `intervalMs` while `enabled` is true.
 */
export function usePolling(callback, intervalMs = 2000, enabled = false) {
  const savedCallback = useRef(callback);

  useEffect(() => {
    savedCallback.current = callback;
  }, [callback]);

  useEffect(() => {
    if (!enabled) return;

    const id = setInterval(() => {
      savedCallback.current();
    }, intervalMs);

    return () => clearInterval(id);
  }, [intervalMs, enabled]);
}
