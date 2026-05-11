/**
 * React hook for WebSocket integration
 */
import { useEffect } from 'react';
import { websocketService, WebSocketMessage } from '../services/websocket';

export const useWebSocket = (
  onMessage: (message: WebSocketMessage) => void,
  token: string | null
) => {
  useEffect(() => {
    if (!token) {
      websocketService.disconnect();
      return;
    }

    websocketService.connect(token);
    const unsubscribe = websocketService.subscribe(onMessage);

    return () => {
      unsubscribe();
    };
  }, [token, onMessage]);

  return {
    send: (message: any) => websocketService.send(message),
    isConnected: () => websocketService.isConnected(),
  };
};

