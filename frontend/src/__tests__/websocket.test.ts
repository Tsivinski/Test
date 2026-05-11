import { websocketService } from '../services/websocket';

describe('WebSocket Service', () => {
  beforeEach(() => {
    websocketService.disconnect();
    const MockWS = jest.fn().mockImplementation(() => ({
      send: jest.fn(),
      close: jest.fn(),
      readyState: 1,
    })) as unknown as typeof WebSocket;
    MockWS.prototype = WebSocket.prototype;
    MockWS.CONNECTING = 0;
    MockWS.OPEN = 1;
    MockWS.CLOSING = 2;
    MockWS.CLOSED = 3;
    global.WebSocket = MockWS;
  });

  it('creates websocket connection with token', () => {
    const token = 'test-token';
    websocketService.connect(token);

    expect(global.WebSocket).toHaveBeenCalledWith(
      expect.stringContaining(`token=${token}`)
    );
  });

  it('disconnects properly', () => {
    websocketService.connect('t');
    websocketService.disconnect();
    expect(websocketService.isConnected()).toBe(false);
  });

  it('subscribes to messages', () => {
    const handler = jest.fn();
    const unsubscribe = websocketService.subscribe(handler);

    expect(typeof unsubscribe).toBe('function');
    unsubscribe();
  });
});

