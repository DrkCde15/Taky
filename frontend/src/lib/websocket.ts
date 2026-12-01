import { baseURL, getAuthToken } from "../utils/api";

function getWsBase(): string {
  if (baseURL) return baseURL.replace(/^http/, "ws").replace(/\/$/, "");
  if (typeof window === "undefined") return "";
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${window.location.host}`;
}

const wsBase = getWsBase();

type WebSocketEventListener = (data: unknown) => void;

class WebSocketClient {
  private ws: WebSocket | null = null;
  private notificationWs: WebSocket | null = null;
  private notificationAttempts = 0;
  private projectId: number | null = null;
  private url: string = "";
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 5;
  private listeners: Record<string, WebSocketEventListener[]> = {};

  connect(projectId: number) {
    if (this.ws && this.projectId === projectId) return;
    this.disconnect();

    this.projectId = projectId;
    this.url = `${wsBase}/ws/projects/${projectId}`;
    this.setupConnection();
  }

  private setupConnection() {
    const token = getAuthToken();
    if (!token) return;
    this.ws = new WebSocket(this.url);

    this.ws.onopen = () => {
      this.ws?.send(JSON.stringify({ token }));
      console.log(`Connected to WS for project ${this.projectId}`);
      this.reconnectAttempts = 0;
    };

    this.ws.onmessage = (event) => this.handleMessage(event);

    this.ws.onclose = () => {
      console.log("WS closed");
      this.attemptReconnect();
    };

    this.ws.onerror = (error) => {
      console.error("WS Error", error);
      this.ws?.close();
    };
  }

  private handleMessage(event: MessageEvent) {
    try {
      const data = JSON.parse(event.data);
      if (data.event && this.listeners[data.event]) {
        this.listeners[data.event].forEach((cb) => cb(data.data));
      }
    } catch (e) {
      console.error("Failed to parse WS message", e);
    }
  }

  /** Canal de notificacoes do usuario, independente do projeto aberto. */
  connectNotifications() {
    if (this.notificationWs && this.notificationWs.readyState <= WebSocket.OPEN) return;
    const token = getAuthToken();
    if (!token) return;
    const url = `${wsBase}/ws/notifications?token=${encodeURIComponent(token)}`;
    const socket = new WebSocket(url);
    this.notificationWs = socket;
    socket.onopen = () => {
      this.notificationAttempts = 0;
    };
    socket.onmessage = (event) => this.handleMessage(event);
    socket.onclose = () => {
      if (this.notificationWs === socket) this.notificationWs = null;
      if (this.notificationAttempts < this.maxReconnectAttempts) {
        this.notificationAttempts++;
        setTimeout(() => this.connectNotifications(), 2000 * this.notificationAttempts);
      }
    };
  }

  disconnectNotifications() {
    this.notificationWs?.close();
    this.notificationWs = null;
  }

  private attemptReconnect() {
    if (this.reconnectAttempts < this.maxReconnectAttempts) {
      this.reconnectAttempts++;
      setTimeout(() => {
        console.log(`Attempting to reconnect... (${this.reconnectAttempts})`);
        this.setupConnection();
      }, 2000 * this.reconnectAttempts);
    }
  }

  disconnect() {
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
    this.projectId = null;
  }

  on(event: string, callback: WebSocketEventListener) {
    if (!this.listeners[event]) {
      this.listeners[event] = [];
    }
    this.listeners[event].push(callback);
  }

  off(event: string, callback: WebSocketEventListener) {
    if (!this.listeners[event]) return;
    this.listeners[event] = this.listeners[event].filter((cb) => cb !== callback);
  }
}

export const wsClient = new WebSocketClient();
