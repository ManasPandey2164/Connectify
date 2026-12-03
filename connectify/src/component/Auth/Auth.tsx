import { useEffect, useState } from 'react';
import { Navigate, Outlet } from 'react-router-dom';
import { useRecoilState } from 'recoil';
import { logined, authChecked, user } from '../../recoil/atom';
import api from '../../lib/api';
import SocketManager from './SocketManager';

export default function Auth() {
    const [isLogined, setIsLogined] = useRecoilState(logined);
    const [isChecked, setIsChecked] = useRecoilState(authChecked);
    const [, setUserState] = useRecoilState(user);
    const [loading, setLoading] = useState(!isChecked && !isLogined);

    useEffect(() => {
        if (isLogined) {
            setLoading(false);
            setIsChecked(true);
            return;
        }

        if (!isChecked) {
            api.get('/api/getuserdetails')
                .then((res) => {
                    if (res.data && res.data.user) {
                        setUserState(res.data.user);
                        setIsLogined(true);
                    } else {
                        setIsLogined(false);
                    }
                })
                .catch(() => {
                    setIsLogined(false);
                })
                .finally(() => {
                    setIsChecked(true);
                    setLoading(false);
                });
        } else {
            setLoading(false);
        }
    }, [isLogined, isChecked, setIsLogined, setIsChecked, setUserState]);

    if (loading) {
        return (
            <div className="h-screen w-screen flex justify-center items-center bg-gray-50 dark:bg-neutral-900">
                <div className="flex flex-col items-center gap-3">
                    <div className="w-10 h-10 border-4 border-cyan-500 border-t-transparent rounded-full animate-spin"></div>
                    <p className="text-gray-600 dark:text-gray-300 font-medium">Restoring session...</p>
                </div>
            </div>
        );
    }

    if (!isLogined) {
        return <Navigate to="/" replace />;
    }

    return (
        <>
            <SocketManager />
            <Outlet />
        </>
    );
}
