/**
 * WebSocket Provider component for app-wide real-time updates
 */
import React, { useCallback } from 'react';
import toast from 'react-hot-toast';
import { useWebSocket } from '../../hooks/useWebSocket';
import { useAuthStore } from '../../store/authStore';
import { useRealtimeStore } from '../../store/realtimeStore';
import { WebSocketMessage } from '../../services/websocket';
import { getAccessToken } from '../../utils/tokenStorage';

export const WebSocketProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user } = useAuthStore();
  const { addEvent, setConnected } = useRealtimeStore();

  const token = getAccessToken();

  const handleMessage = useCallback((message: WebSocketMessage) => {
    // Add event to store
    addEvent({
      id: Math.random().toString(36),
      type: message.type,
      data: message.data,
      timestamp: message.timestamp || new Date().toISOString(),
    });

    // Handle specific event types
    switch (message.type) {
      case 'connected':
        setConnected(true);
        // Не показываем тост при каждом переподключении — иначе спам при навигации/рефреше токена.
        break;

      case 'document_uploaded':
        toast.success(`Документ загружен: ${message.data.filename}`);
        break;

      case 'document_processing':
        // Прогресс в realtimeStore; DocumentDetails подхватывает document_id + progress.
        break;

      case 'document_processed':
        toast.success(`Документ обработан: ID ${message.data.document_id}`);
        break;

      case 'document_error':
        toast.error(`Ошибка документа: ${message.data.error}`, {
          id: message.data?.document_id
            ? `ws-doc-error-${message.data.document_id}`
            : 'ws-doc-error',
        });
        break;

      case 'user_notification':
        const level = message.data.level || 'info';
        if (level === 'error') {
          toast.error(message.data.message, { id: 'ws-user-notification-error' });
        } else if (level === 'warning') {
          toast(message.data.message, { icon: '⚠️' });
        } else {
          toast.success(message.data.message);
        }
        break;

      case 'model_updated':
        if (user?.role === 'admin') {
          toast.success(
            `Модель обновлена: ${message.data.model_name} v${message.data.version}`,
          );
        }
        break;

      default:
        console.log('Unknown WebSocket message type:', message.type);
    }
  }, [addEvent, setConnected, user]);

  useWebSocket(handleMessage, token);

  return <>{children}</>;
};

