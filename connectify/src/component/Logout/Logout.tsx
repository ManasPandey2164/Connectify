import { useEffect } from "react";
import { useSetRecoilState } from "recoil";
import { logined, authChecked, user, websocketstate } from "../../recoil/atom";
import api from "../../lib/api";

export default function Logout() {
    const setLogined = useSetRecoilState(logined);
    const setAuthChecked = useSetRecoilState(authChecked);
    const setUser = useSetRecoilState(user);
    const setWs = useSetRecoilState(websocketstate);

    useEffect(() => {
        api.post("/api/logout")
            .catch((err) => console.error("Logout request error:", err))
            .finally(() => {
                setLogined(false);
                setAuthChecked(true);
                setUser({ name: "", email: "", _id: "" });
                setWs((oldWs) => {
                    if (oldWs) {
                        try {
                            oldWs.close();
                        } catch {
                            // ignore
                        }
                    }
                    return null;
                });
                window.location.href = "/";
            });
    }, [setLogined, setAuthChecked, setUser, setWs]);

    return (
        <div className="h-screen w-screen flex justify-center items-center bg-gray-50 dark:bg-neutral-900">
            <div className="flex flex-col items-center gap-3">
                <div className="w-10 h-10 border-4 border-cyan-500 border-t-transparent rounded-full animate-spin"></div>
                <h1 className="text-gray-700 dark:text-gray-200 font-semibold">Logging out...</h1>
            </div>
        </div>
    );
}