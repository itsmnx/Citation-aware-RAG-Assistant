import { createContext, useContext } from "react";
import { useApi } from "../hooks/useApi.js";
import { api } from "../services/api.js";

const HealthContext = createContext({ data: null, error: null, loading: true, reload: () => {} });

// One health check shared by the header indicator and the dashboard.
export function HealthProvider({ children }) {
  const health = useApi(api.health);
  return <HealthContext.Provider value={health}>{children}</HealthContext.Provider>;
}

export const useHealth = () => useContext(HealthContext);
