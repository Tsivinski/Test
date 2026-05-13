/**
 * WebSocket service for real-time updates
 */

export interface WebSocketMessage {
  type: string;
  data: any;
  timestamp?: string;
}

export type MessageHandler = (message: WebSocketMessage) => void;

function getWsBase(): string {
  const explicit = process.env.REACT_APP_WS_URL?.trim();
  if (explicit) {
    return explicit.replace(/\/$/, '');
  }
  const api = process.env.REACT_APP_API_URL?.trim();
  if (api) {
    try {
      const u = new URL(api);
      const wsProto = u.protocol === 'https:' ? 'wss:' : 'ws:';
      return `${wsProto}//${u.host}`;
    } catch {
      /* ignore */
    }
  }
  return 'ws://127.0.0.1:8000';
}

class WebSocketService {
  private ws: WebSocket | null = null;
  private reconnectTimeout: NodeJS.Timeout | null = null;
  private messageHandlers: Set<MessageHandler> = new Set();
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 5;
  private reconnectDelay = 2000;
  /** Токен активного (или последнего) соединения — при смене access token нужен переподключение. */
  private activeToken: string | null = null;
  private intentionalClose = false;
  private readonly debug = process.env.NODE_ENV !== 'production';

  connect(token: string) {
    this.intentionalClose = false;
    if (this.reconnectTimeout) {
      clearTimeout(this.reconnectTimeout);
      this.reconnectTimeout = null;
    }

    if (
      this.ws &&
      (this.ws.readyState === WebSocket.OPEN || this.ws.readyState === WebSocket.CONNECTING)
    ) {
      if (this.activeToken === token) {
        return;
      }
      try {
        this.ws.onclose = null;
        this.ws.close();
      } catch {
        /* ignore */
      }
      this.ws = null;
    }

    this.activeToken = token;
    const wsUrl = `${getWsBase()}/ws?token=${token}`;
    
    try {
      this.ws = new WebSocket(wsUrl);

      this.ws.onopen = () => {
        if (this.debug) {
          console.log('WebSocket connected');
        }
        this.reconnectAttempts = 0;
      };

      this.ws.onmessage = (event) => {
        try {
          const message: WebSocketMessage = JSON.parse(event.data);
          this.handleMessage(message);
        } catch (error) {
          console.error('Failed to parse WebSocket message:', error);
        }
      };

      this.ws.onerror = (error) => {
        if (this.debug) {
          console.error('WebSocket error:', error);
        }
      };

      this.ws.onclose = (event) => {
        if (this.debug) {
          console.log('WebSocket disconnected', event.code, event.reason || '');
        }
        if (this.intentionalClose || event.code === 1000) {
          return;
        }
        this.attemptReconnect(token);
      };
    } catch (error) {
      console.error('Failed to create WebSocket:', error);
    }
  }

  disconnect() {
    this.intentionalClose = true;
    if (this.reconnectTimeout) {
      clearTimeout(this.reconnectTimeout);
      this.reconnectTimeout = null;
    }

    if (this.ws) {
      try {
        this.ws.onclose = null;
        this.ws.close();
      } catch {
        /* ignore */
      }
      this.ws = null;
    }

    this.activeToken = null;
    this.reconnectAttempts = 0;
  }

  private attemptReconnect(token: string) {
    if (this.intentionalClose) {
      return;
    }
    if (this.reconnectAttempts >= this.maxReconnectAttempts) {
      console.error('Max reconnect attempts reached');
      return;
    }

    this.reconnectAttempts++;
    const delay = this.reconnectDelay * Math.pow(2, this.reconnectAttempts - 1);

    if (this.debug) {
      console.log(`Attempting to reconnect in ${delay}ms (attempt ${this.reconnectAttempts})`);
    }

    this.reconnectTimeout = setTimeout(() => {
      this.reconnectTimeout = null;
      this.connect(token);
    }, delay);
  }

  private handleMessage(message: WebSocketMessage) {
    if (this.debug) {
      console.log('Received WebSocket message:', message);
    }
    this.messageHandlers.forEach((handler) => {
      try {
        handler(message);
      } catch (error) {
        console.error('Error in message handler:', error);
      }
    });
  }

  subscribe(handler: MessageHandler) {
    this.messageHandlers.add(handler);
    
    return () => {
      this.messageHandlers.delete(handler);
    };
  }

  send(message: any) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(message));
    } else {
      console.warn('WebSocket not connected, cannot send message');
    }
  }

  isConnected(): boolean {
    return this.ws?.readyState === WebSocket.OPEN;
  }
}

export const websocketService = new WebSocketService();

