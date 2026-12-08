import { useSyncExternalStore } from "react";

import type { DashboardState, DashboardStore } from "./DashboardStore";

export function useDashboard(store: DashboardStore): DashboardState {
  return useSyncExternalStore(store.subscribe, store.getSnapshot);
}
