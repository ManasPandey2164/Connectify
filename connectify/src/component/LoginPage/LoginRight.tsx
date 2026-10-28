import { Input } from "@nextui-org/react";
import { useNavigate } from "react-router-dom";
import { useRef, useState } from "react";
import { useToast } from '@chakra-ui/react';
import { useSetRecoilState } from "recoil";
import { logined, authChecked } from "../../recoil/atom";
import api from "../../lib/api";

export default function LoginRight() {
    const navigate = useNavigate();
    const toast = useToast();
    const setLogined = useSetRecoilState(logined);
    const setAuthChecked = useSetRecoilState(authChecked);
    const [loading, setLoading] = useState(false);

    const email = useRef<HTMLInputElement>(null);
    const password = useRef<HTMLInputElement>(null);

    function loginUser() {
        const user = {
            email: email.current?.value,
            password: password.current?.value
        };

        if (!user.email || !user.password) {
            toast({
                title: 'Error',
                description: 'Please enter both email and password',
                status: 'error',
                duration: 2000,
                isClosable: true,
            });
            return;
        }

        setLoading(true);
        api.post('/api/login', user)
            .then(() => {
                toast({
                    title: 'Login',
                    description: "Login successful",
                    status: 'success',
                    duration: 2000,
                    isClosable: true,
                });
                setLogined(true);
                setAuthChecked(true);
                navigate('/dashboard');
            })
            .catch((err) => {
                const msg = err.response?.data?.message || err.customMessage || "Login failed";
                toast({
                    title: 'Error',
                    description: msg,
                    status: 'error',
                    duration: 2000,
                    isClosable: true,
                });
            })
            .finally(() => {
                setLoading(false);
            });
    }

    return (
        <div className="sm:w-2/5 h-full bg-white sm:rounded-none">
            <div className="pt-6 sm:pt-0 sm:w-full h-full flex sm:justify-center items-center flex-col gap-3">
                <div className="text-3xl font-bold">
                    Login
                </div>
                <div className="sm:w-3/5 flex justify-center items-center flex-col gap-3">
                    <Input type="email" label="Email" ref={email} />
                    <Input type="password" label="Password" ref={password} onKeyDown={(e) => e.key === 'Enter' && loginUser()} />
                </div>
                <button onClick={loginUser} disabled={loading} className="p-[3px] relative cursor-pointer">
                    <div className="absolute inset-0 bg-gradient-to-r from-indigo-500 to-purple-500 rounded-lg" />
                    <div className="px-8 py-2 bg-black rounded-[6px] relative group transition duration-200 text-white hover:bg-transparent">
                        {loading ? "Logging in..." : "Login"}
                    </div>
                </button>
                <div className="text-slate-600">
                    Not a member? <span className="text-blue-500 cursor-pointer" onClick={() => navigate('/register')}>Sign Up</span>
                </div>
            </div>
        </div>
    );
}