import { atom } from 'recoil';

export const logined = atom<boolean>({
    key: "logined",
    default: false,
});

export const authChecked = atom<boolean>({
    key: "authChecked",
    default: false,
});

export const user = atom<{
    name: string;
    email: string;
    _id: string;
    id?: string;
    role?: "USER" | "ADMIN" | string;
    is_active?: boolean;
}>({
    key: "user",
    default: {
        name: "",
        email: "",
        _id: "",
        role: "USER",
    },
});

export const websocketstate = atom<WebSocket | null>({
    key: "websocketstate",
    default: null,
});

const defaultApiUrl = import.meta.env.VITE_API_URL || "";
const defaultWsUrl =
    import.meta.env.VITE_WS_URL ||
    (typeof window !== "undefined"
        ? `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.host}/ws`
        : "ws://localhost:8000/ws");

export const apiURL = atom<string>({
    key: "api",
    default: defaultApiUrl,
});

export const wsURL = atom<string>({
    key: "ws",
    default: defaultWsUrl,
});