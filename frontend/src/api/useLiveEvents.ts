import { useEffect, useState } from "react";
import type { WsEvent } from "../types";

const WS_URL = import.meta.env.VITE_WS_URL || "ws://localhost:8000/ws";

export function useLiveEvents(onEvent?: (evt: WsEvent) => void) {
  const [connected, setConnected] = useState(false);
  const [lastEvent, setLastEvent] = useState<WsEvent | null>(null);

  useEffect(() => {
    let socket: WebSocket | null = null;
    let reconnectTimer: number | undefined;
    let cancelled = false;

    function connect() {
      if (cancelled) return;
      try {
        socket = new WebSocket(WS_URL);
        socket.onopen = () => setConnected(true);
        socket.onclose = () => {
          setConnected(false);
          if (!cancelled) reconnectTimer = window.setTimeout(connect, 3000);
        };
        socket.onerror = () => setConnected(false);
        socket.onmessage = (msg) => {
          try {
            const parsed = JSON.parse(msg.data) as WsEvent;
            setLastEvent(parsed);
            onEvent?.(parsed);
          } catch {
            // ignore malformed message
          }
        };
      } catch {
        setConnected(false);
      }
    }

    connect();
    return () => {
      cancelled = true;
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      socket?.close();
    };
  }, [onEvent]);

  return { connected, lastEvent };
}
