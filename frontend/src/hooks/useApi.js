import { useCallback, useEffect, useState } from "react";

// Runs an API call on mount and exposes { data, error, loading, reload }.
export function useApi(fetcher) {
  const [state, setState] = useState({ data: null, error: null, loading: true });

  const load = useCallback(() => {
    let cancelled = false;
    setState((s) => ({ ...s, loading: true, error: null }));
    fetcher()
      .then((data) => !cancelled && setState({ data, error: null, loading: false }))
      .catch((error) => !cancelled && setState({ data: null, error: error.message, loading: false }));
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => load(), [load]);
  return { ...state, reload: load };
}
