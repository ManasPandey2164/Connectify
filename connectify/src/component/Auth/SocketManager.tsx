import { useEffect, useRef } from "react";
import { useToast } from "@chakra-ui/react";
import { useRecoilValue, useSetRecoilState } from "recoil";
import { authChecked, logined, websocketstate, wsURL } from "../../recoil/atom";
import api from "../../lib/api";

/** Owns the authenticated WebSocket for the whole protected app, including /meeting. */
export default function SocketManager() {
  const isLogined = useRecoilValue(logined);
  const wsurl = useRecoilValue(wsURL);
  const setWebSocket = useSetRecoilState(websocketstate);
  const setLogined = useSetRecoilState(logined);
  const setAuthChecked = useSetRecoilState(authChecked);
  const toast = useToast();
  const toastRef = useRef(toast);
  toastRef.current = toast;

  useEffect(() => {
    if (!isLogined) {
      setWebSocket(null);
      return;
    }

    let cancelled = false;
    let socket: WebSocket | null = null;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;

    const scheduleReconnect = (delay: number) => {
      if (cancelled || reconnectTimer) return;
      reconnectTimer = setTimeout(() => {
        reconnectTimer = null;
        connect();
      }, delay);
    };

    const connect = () => {
      if (cancelled) return;
      if (socket && (socket.readyState === WebSocket.CONNECTING || socket.readyState === WebSocket.OPEN)) return;

      try {
        const current = new WebSocket(wsurl);
        socket = current;

        current.onopen = () => {
          if (cancelled) {
            current.close();
            return;
          }
          setWebSocket(current);
          try {
            current.send(JSON.stringify({ type: "presence.query" }));
          } catch (error) {
            console.warn("Initial presence query failed:", error);
          }
          toastRef.current({ title: "Connected", description: "Connected to signaling server", status: "success", duration: 1800, isClosable: true });
        };

        current.onclose = (event) => {
          if (socket === current) socket = null;
          setWebSocket((active) => active === current ? null : active);
          if (cancelled) return;

          if (event.code === 1008) {
            // Go through the shared Axios interceptor so concurrent REST and
            // WebSocket expiry cannot rotate the same refresh session twice.
            api.get("/api/v1/users/me").then(() => {
              scheduleReconnect(500);
            }).catch(() => {
              if (!cancelled) {
                toastRef.current({ title: "Session expired", description: "Please sign in again to reconnect.", status: "warning", duration: 4000, isClosable: true });
                setLogined(false);
                setAuthChecked(true);
              }
            });
          } else {
            scheduleReconnect(3000);
          }
        };

        current.onerror = (error) => console.error("WebSocket error:", error);
      } catch (error) {
        console.error("Could not initialize WebSocket:", error);
        scheduleReconnect(3000);
      }
    };

    connect();

    return () => {
      cancelled = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      const active = socket;
      socket = null;
      if (active && active.readyState < WebSocket.CLOSING) active.close();
      setWebSocket((current) => current === active ? null : current);
    };
  }, [isLogined, wsurl, setWebSocket, setLogined, setAuthChecked]);

  return null;
}
