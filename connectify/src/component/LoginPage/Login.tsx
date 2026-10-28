import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import LoginLeft from './LoginLeft';
import LoginRight from './LoginRight';
import logo from '../../assets/logo.png';

export default function Login() {
    const [currentTime, setCurrentTime] = useState<string>(() => {
        // Initial time in desired format
        return new Date().toLocaleString('en-GB', {
            hour: '2-digit',
            minute: '2-digit',
            weekday: 'short',
            day: '2-digit',
            month: 'short',
        });
    });

    const navigate = useNavigate();

    useEffect(() => {
        // Update the time every second
        const interval = setInterval(() => {
            setCurrentTime(new Date().toLocaleString('en-GB', {
                hour: '2-digit',
                minute: '2-digit',
                weekday: 'short',
                day: '2-digit',
                month: 'short',
            }));
        }, 1000); // Updates every second

        // Clear interval on component unmount
        return () => clearInterval(interval);
    }, []);

    return (
        <div className="min-h-screen w-screen hidden-scrollbar flex flex-col">
            <div className="flex justify-between items-center pl-8 pr-8">
                <div className="flex items-center h-20 bg-white">
                    <img src={logo} alt="logo" className="w-12" />
                    <h1 className="text-4xl font-logo text-slate-600">Connectify</h1>
                </div>
                <div className="flex items-center gap-3">
                    <div className='text-xl font-logo hidden sm:block'>{currentTime}</div>
                    <button onClick={() => navigate("/register")} className="bg-cyan-500 hover:bg-cyan-700 transition-all text-white px-4 py-2 rounded-md">
                        Sign Up
                    </button>
                </div>
            </div>

            <div className="flex flex-col sm:flex-row w-full h-full items-center flex-grow">
                <LoginLeft />
                <LoginRight />
            </div>
        </div>
    );
}
