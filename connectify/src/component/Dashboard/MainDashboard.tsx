import { IconUserSearch, IconArrowRight, IconX, IconVideo, IconPhoneOff } from '@tabler/icons-react';
import { Input, Button } from "@nextui-org/react";
import { useToast } from '@chakra-ui/react';
import { useEffect, useRef, useState } from 'react';
import { websocketstate, user } from "../../recoil/atom";
import { useRecoilValue } from 'recoil';
import { useNavigate, Route, Routes, useLocation } from 'react-router-dom';
import sampleimage from "../../assets/sample.png";
import Request from "../Request/Request";
import Chat from "../Chat/Chat";
import Profile from "../Profile/Profile";
import api from "../../lib/api";

export default function MainDashboard() {
    const webs = useRecoilValue(websocketstate);
    const [incoming, setIncoming] = useState<any>(null);

    const location = useLocation();
    const isChatRoute = location.pathname.startsWith('/dashboard/chat');
    const isProfileRoute = location.pathname === '/dashboard/profile';
    const icecandidatebuffer = useRef<any[]>([]);

    useEffect(() => {
        if (webs) {
            const handler = async (event: MessageEvent) => {
                try {
                    const data = JSON.parse(event.data);
                    // Handle incoming offer
                    if (data.type === "offer") {
                        setIncoming(data);
                    }
                    if (data.type === "ICEcandidate") {
                        icecandidatebuffer.current.push(data.candidate);
                    }
                    if (data.type === "call-ended") {
                        setIncoming(null);
                    }
                } catch (e) {
                    console.error("Failed to parse WebSocket message:", e);
                }
            };

            webs.addEventListener("message", handler);
            return () => {
                webs.removeEventListener("message", handler);
            };
        }
    }, [webs]);

    return (
        <div className="w-full h-full flex flex-col sm:flex-row relative">
            {incoming && (
                <Incomingbox data={incoming} setIncoming={setIncoming} webs={webs} icecandidate={icecandidatebuffer} />
            )}

            {isChatRoute || isProfileRoute ? (
                <div className="w-full h-full">
                    <Routes>
                        <Route path='chat' element={<Chat />} />
                        <Route path='chat/:conversationId' element={<Chat />} />
                        <Route path='profile' element={<Profile />} />
                    </Routes>
                </div>
            ) : (
                <>
                    <Routes>
                        <Route index element={<Contactboard />} />
                        <Route path='request' element={<Request />} />
                    </Routes>

                    <div className="w-full">
                        {incoming === null && <Rightbox />}
                    </div>
                </>
            )}
        </div>
    );
}

function Contactboard() {
    const [flag, setFlag] = useState(false);
    const [contact, setContact] = useState<any>(null);
    const emil = useRef<HTMLInputElement>(null);
    const toast = useToast();

    function ontype() {
        if (!emil.current?.value) return;
        api.post('/api/finduser', { email: emil.current?.value })
            .then((res) => {
                setFlag(true);
                setContact(res.data.user);
            })
            .catch((err) => {
                const msg = err.response?.data?.message || err.customMessage || "User not found";
                toast({
                    title: "User not found",
                    description: msg,
                    status: "warning",
                    duration: 2000,
                    isClosable: true,
                });
            });
    }

    return (
        <div className="h-full w-full sm:w-max flex items-center flex-col p-2 bg-white">
            <div className='flex gap-2 items-center'>
                {flag === false ? <IconUserSearch className='h-8 w-8 text-gray-600' /> : <IconX onClick={() => setFlag(false)} className='h-8 w-8 cursor-pointer text-gray-600 hover:text-red-500' />}
                <Input ref={emil} placeholder='Search User by email' className='sm:w-96 w-full' onKeyDown={(e) => e.key === 'Enter' && ontype()} />
                <IconArrowRight onClick={ontype} className='h-10 w-10 cursor-pointer text-cyan-600 hover:text-cyan-700' />
            </div>
            {flag === false ? <Contacts /> : <UserProfile contact={contact} />}
        </div>
    );
}

function Contacts() {
    const [contacts, setContacts] = useState<Contact[]>([]);

    useEffect(() => {
        api.get('/api/getcontacts')
            .then((res) => {
                setContacts(res.data.contacts || []);
            })
            .catch((err) => {
                console.error("Failed to load contacts:", err);
            });
    }, []);

    if (contacts.length === 0) {
        return (
            <div className="h-full w-max flex justify-center items-center p-6 text-gray-500">
                <h1>No contacts found</h1>
            </div>
        );
    }

    return (
        <div className="h-full w-full flex flex-col items-center p-2 sm:p-0">
            {contacts.map((contact) => (
                <ContactCard key={contact._id || contact.id} contact={contact} />
            ))}
        </div>
    );
}

interface Contact {
    id?: string;
    _id: string;
    name: string;
    userId: string;
}

function ContactCard({ contact }: { contact: Contact }) {
    const navigate = useNavigate();
    function call(id: string) {
        navigate('/meeting', { state: { type: 'call', id: id, name: contact.name } });
    }

    return (
        <div className="h-20 w-11/12 sm:w-96 flex justify-between items-center bg-gray-100 dark:bg-gray-800 rounded-lg sm:p-4 m-2 shadow-sm">
            <div className="flex items-center">
                <h1 className="ml-4 font-medium text-gray-800 dark:text-gray-100">{contact.name}</h1>
            </div>
            <div className="flex items-center">
                <IconVideo onClick={() => call(contact.userId)} className="h-8 w-8 text-cyan-600 hover:scale-125 cursor-pointer transition-all" />
            </div>
        </div>
    );
}

function UserProfile({ contact }: { contact: any }) {
    const toast = useToast();

    function onAdd() {
        api.post('/api/request/send', { contact_id: contact._id || contact.id })
            .then((res) => {
                toast({
                    title: 'Request Sent',
                    description: res.data?.message || "The request has been sent",
                    status: 'success',
                    duration: 2000,
                    isClosable: true,
                });
            })
            .catch((err) => {
                const msg = err.response?.data?.message || err.customMessage || "Failed to send request";
                toast({
                    title: 'Error',
                    description: msg,
                    status: 'error',
                    duration: 2000,
                    isClosable: true,
                });
            });
    }

    return (
        <div className="w-full mt-4 flex flex-row justify-between items-center border border-gray-200 rounded-lg p-3 hover:bg-slate-50 transition-colors">
            <div>
                <h1 className='text-xl font-bold text-gray-800'>{contact.name}</h1>
                <h2 className='text-sm text-gray-500'>{contact.email}</h2>
            </div>
            <div>
                <Button onClick={onAdd} color="primary">Send Request</Button>
            </div>
        </div>
    );
}

function Rightbox() {
    const userState = useRecoilValue(user);
    return (
        <div className="h-full w-full hidden sm:flex justify-center items-center">
            <div className="flex justify-center items-center flex-col gap-2">
                <img src={sampleimage} alt="video call" className="h-96 w-110 object-contain" />
                <div className="text-xl font-semibold text-gray-800">Welcome, {userState.name || 'Friend'}!</div>
                <div className="text-gray-500">Ready to connect with your team or loved ones? Start or join a call now!</div>
            </div>
        </div>
    );
}

function Incomingbox({ data, setIncoming, webs, icecandidate }: { data: any; setIncoming: React.Dispatch<any>; webs: WebSocket | null; icecandidate: any }) {
    const navigate = useNavigate();
    const toast = useToast();

    useEffect(() => {
        const audio = new Audio('/ringtone.mp3');
        audio.loop = true;
        audio.play().catch(() => {
            // Audio autoplay policy
        });

        return () => {
            audio.pause();
        };
    }, []);

    return (
        <div className='absolute z-50 top-0 sm:static left-0 h-full w-full sm:bg-gray-200 dark:bg-gray-800 flex justify-center items-center'>
            <div className='flex justify-center items-center flex-col gap-4 bg-gradient-to-br from-blue-600 to-indigo-700 p-10 rounded-2xl text-white shadow-2xl'>
                <h1 className='text-3xl font-bold'>{data.name} is calling...</h1>
                <div className='flex gap-6 mt-2'>
                    <Button
                        onClick={() => {
                            setIncoming(null);
                            navigate('/meeting', { state: { ...data, icecandidate: [...icecandidate.current] } });
                        }}
                        className='bg-green-500 hover:bg-green-600 rounded-full h-16 w-16 min-w-0 p-0 shadow-lg'
                    >
                        <IconVideo stroke={2} size={32} color='white' />
                    </Button>
                    <Button
                        onClick={() => {
                            setIncoming(null);
                            webs?.send(JSON.stringify({ type: "call-rejected", userId: data.userId }));
                            toast({
                                title: 'Call Rejected',
                                description: "Call Rejected",
                                status: 'info',
                                duration: 2000,
                                isClosable: true,
                            });
                        }}
                        className='bg-red-500 hover:bg-red-600 rounded-full h-16 w-16 min-w-0 p-0 shadow-lg'
                    >
                        <IconPhoneOff stroke={2} size={32} color='white' />
                    </Button>
                </div>
            </div>
        </div>
    );
}