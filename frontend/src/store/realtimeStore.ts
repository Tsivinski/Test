/**
 * Zustand store for real-time WebSocket events
 */
import { create } from 'zustand';

interface RealtimeEvent {
  id: string;
  type: string;
  data: any;
  timestamp: string;
}

interface RealtimeState {
  events: RealtimeEvent[];
  isConnected: boolean;
  lastUpdate: string | null;
  
  addEvent: (event: RealtimeEvent) => void;
  setConnected: (connected: boolean) => void;
  clearEvents: () => void;
}

export const useRealtimeStore = create<RealtimeState>((set) => ({
  events: [],
  isConnected: false,
  lastUpdate: null,

  addEvent: (event) =>
    set((state) => ({
      events: [event, ...state.events].slice(0, 100), // Keep last 100 events
      lastUpdate: event.timestamp,
    })),

  setConnected: (connected) =>
    set({ isConnected: connected }),

  clearEvents: () =>
    set({ events: [], lastUpdate: null }),
}));

