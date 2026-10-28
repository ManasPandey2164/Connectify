import { Input } from "@nextui-org/react";
import { useNavigate } from "react-router-dom";
import { useRef, useState } from "react";
import { useToast } from '@chakra-ui/react';
import logo from "../../assets/logo.png";
import api from "../../lib/api";

export default function Right() {
    const navigate = useNavigate();
    const toast = useToast();
    const [loading, setLoading] = useState(false);

    const name = useRef<HTMLInputElement>(null);
    const email = useRef<HTMLInputElement>(null);
    const password = useRef<HTMLInputElement>(null);

    function registerUser() {
        const user = {
            name: name.current?.value,
            email: email.current?.value,
            password: password.current?.value,
        };

        if (user.name && user.email && user.password) {
            setLoading(true);
            api.post('/api/register', user)
                .then(() => {
                    toast({
                        title: 'Account created.',
                        description: "We've created your account for you.",
                        status: 'success',
                        duration: 2000,
                        isClosable: true,
                    });
                    setTimeout(() => {
                        navigate('/');
                    }, 1500);
                })
                .catch((err) => {
                    const msg = err.response?.data?.message || err.customMessage || "Registration failed";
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
        } else {
            toast({
                title: 'Error',
                description: "Please fill all the fields",
                status: 'error',
                duration: 2000,
                isClosable: true,
            });
        }
    }

    return (
        <div className="sm:w-2/5 h-full sm:bg-white sm:pb-14 sm:pr-6">
            <div className="pt-6 sm:pt-0 sm:w-full h-full flex sm:justify-center items-center flex-col gap-4">
                <div className="flex items-center h-20">
                    <img src={logo} alt="logo" className="w-12" />
                    <h1 className="text-4xl font-logo text-white sm:text-slate-600">Connectify</h1>
                </div>
                <div className="text-3xl font-bold text-white sm:text-slate-600">
                    Register with us
                </div>
                <div className="w-4/5 sm:w-3/5 flex justify-center items-center flex-col gap-3">
                    <Input type="text" label="Name" ref={name} />
                    <Input type="email" label="Email" ref={email} />
                    <Input type="password" label="Password" ref={password} onKeyDown={(e) => e.key === 'Enter' && registerUser()} />
                </div>
                <button onClick={registerUser} disabled={loading} className="p-[3px] relative cursor-pointer">
                    <div className="absolute inset-0 bg-gradient-to-r from-indigo-500 to-purple-500 rounded-lg" />
                    <div className="px-8 py-2 bg-black rounded-[6px] relative group transition duration-200 text-white hover:bg-transparent">
                        {loading ? "Registering..." : "Register"}
                    </div>
                </button>
                <div className="text-white sm:text-slate-600">
                    Have an Account? <span className="text-blue-500 cursor-pointer" onClick={() => navigate('/')}>Login </span>
                </div>
            </div>
        </div>
    );
}