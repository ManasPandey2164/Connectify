import React, { useEffect, useRef, useState } from 'react';
import { useToast } from '@chakra-ui/react';
import { websocketstate, user } from '../../recoil/atom';
import { useRecoilValue } from 'recoil';
import Calling from './Calling';
import LiveCall from './LiveCall';
import { useLocation, useNavigate } from 'react-router-dom';

const Videocall: React.FC = () => {

  const configuration: RTCConfiguration = {
    iceServers: import.meta.env.VITE_ICE_SERVERS
      ? JSON.parse(import.meta.env.VITE_ICE_SERVERS)
      : [
          { urls: 'stun:stun1.l.google.com:19302' },
          { urls: 'stun:stun2.l.google.com:19302' },
        ],
  };
  const [peerConnection,setperrConnection] = useState<RTCPeerConnection | null>(null);

  function iceconnectionstate(){
    if(peerConnection === null) return;
    const state = peerConnection?.iceConnectionState;

    if(state === "disconnected" || state === "failed" || state === "closed"){
      toast({
        title: 'Call ended',
        description: 'The call has ended',
        status: 'error',
        duration: 4000,
        isClosable: true,
      });
      navigate("/dashboard");
    }
  }

  const createPeerConnection = () => {
    const peerConnection = new RTCPeerConnection(configuration);

    return peerConnection;
  }

  const [mediaStream, setMediaStream] = useState<MediaStream | null>(null);

  const intervalRef = useRef<number | null>(null);
  const location = useLocation();
  const navigate = useNavigate();
  const dataa = location.state as any;
  const websocket = useRecoilValue(websocketstate);
  const User = useRecoilValue(user);
  const icecandidatebuffer = useRef<any[]>(Array.isArray(dataa?.icecandidate) ? dataa.icecandidate : []);
  const tracksAddedRef = useRef(false);
  const callStartedRef = useRef(false);

  const [state,setState] = useState(0);

  const toast = useToast();

  useEffect(() => {
    if (!dataa || !["call", "offer"].includes(dataa.type)) {
      navigate("/dashboard", { replace: true });
    }
  }, [dataa, navigate]);

  async function flushIceCandidates(connection: RTCPeerConnection) {
    if (!connection.remoteDescription) return;
    const queued = [...icecandidatebuffer.current];
    icecandidatebuffer.current = [];
    for (const candidate of queued) {
      try {
        await connection.addIceCandidate(new RTCIceCandidate(candidate));
      } catch (error) {
        console.warn("Could not apply queued ICE candidate:", error);
      }
    }
  }

  async function connection() {

    if (dataa.type === "call" && websocket && peerConnection) {
      const offer = await peerConnection.createOffer();
      await peerConnection.setLocalDescription(offer);

      websocket.send(JSON.stringify({ type: "offer", offer: offer, userId: dataa.id, name: User.name }));

      setState(1);
      intervalRef.current = setTimeout(() => {
        toast({
          title: 'Call ended',
          description: 'The user did not answer the call',
          status: 'error',
          duration: 5000,
          isClosable: true,
        });
        intervalRef.current && clearInterval(intervalRef.current);
        intervalRef.current = null;
        peerConnection.close();
        websocket?.send(JSON.stringify({type:"call-ended",userId: dataa.id || dataa.userId}));
        navigate(-1);
      },30000);
    }
    if(dataa.type === "offer" && peerConnection){
      await acceptCall(dataa,peerConnection);
      setState(1);
    }
  }

  useEffect(() => {
    if (!peerConnection || !mediaStream || !websocket || callStartedRef.current) return;

    if (!tracksAddedRef.current) {
      mediaStream.getTracks().forEach((track) => peerConnection.addTrack(track, mediaStream));
      tracksAddedRef.current = true;
    }

    callStartedRef.current = true;
    connection().catch((error) => {
      console.error("Could not initialize call:", error);
      toast({ title: "Could not start call", description: "Check your network and camera/microphone permissions, then try again.", status: "error", duration: 4000, isClosable: true });
      peerConnection.close();
      navigate("/dashboard");
    });
  }, [peerConnection, mediaStream, websocket]);
  
  async function acceptCall(data: any,peerConnection1:RTCPeerConnection | null) {

      if(peerConnection1){
        await peerConnection1.setRemoteDescription(data.offer);
        await flushIceCandidates(peerConnection1);
        const answer = await peerConnection1.createAnswer();
        await peerConnection1.setLocalDescription(answer);
        websocket?.send(JSON.stringify({ type: "answer", answer: answer, userId: data.userId }));
        
    }
  }

  async function answerCall(data:any,peerConnection:RTCPeerConnection | null){ 

    if (peerConnection) {
      await peerConnection.setRemoteDescription(data.answer);
      await flushIceCandidates(peerConnection);
    }
  }

  useEffect(() => {
    const getUserMedia = async () => {
      try {
        setMediaStream( await navigator.mediaDevices.getUserMedia({
          video: {
            facingMode: 'user',
            width: { ideal: 1280 },
            height: { ideal: 720 },
          },
          audio: true,
        }))
        
      } catch (error) {
        console.error("Camera/microphone permission failed:", error);
        toast({
          title: 'Camera or microphone unavailable',
          description: 'Allow camera and microphone access, then start the call again.',
          status: 'error',
          duration: 5000,
          isClosable: true,
        });
        navigate("/dashboard");
      }
    };

    if(mediaStream === null)getUserMedia();

    return () => {
        mediaStream?.getTracks().forEach(track => track.stop());
    };
  }, [mediaStream]);

  useEffect(()=>{
    if(mediaStream){
       setperrConnection(createPeerConnection());
    }
  },[mediaStream]);

  useEffect(() => {
    if (!websocket) return;

    const handleMessage = async (event: MessageEvent) => {
      try {
        const data = JSON.parse(event.data);

        // Handle incoming answer
        if (data.type === "answer") {
          intervalRef.current && clearInterval(intervalRef.current);
          await answerCall(data, peerConnection);
          setState(1);
        }

        // Handle incoming ICE candidates
        if (data.type === "ICEcandidate") {
          await addIceCandidate(data.candidate);
        }
        // Handle call rejection
        if (data.type === "call-rejected") {
          intervalRef.current && clearInterval(intervalRef.current);
          peerConnection?.close();
          setperrConnection(null);
          navigate(-1);
          toast({
            title: 'Call rejected',
            description: data.message || 'The user rejected the call',
            status: 'error',
            duration: 5000,
            isClosable: true,
          });
        }

        if (data.type === "call-ended") {
          peerConnection?.close();
          setperrConnection(null);
          toast({
            title: 'Call ended',
            description: 'The call has ended',
            status: 'success',
            duration: 5000,
            isClosable: true,
          });
          navigate(-1);
        }
      } catch (e) {
        // Not a JSON message for this handler
      }
    };

    websocket.addEventListener("message", handleMessage);
    return () => {
      websocket.removeEventListener("message", handleMessage);
    };
  }, [websocket, peerConnection, toast, navigate]);

  async function addIceCandidate(candidate: any) {
    if (!candidate) return;
    if (peerConnection?.remoteDescription) {
      try {
        await peerConnection.addIceCandidate(new RTCIceCandidate(candidate));
      } catch (error) {
        console.warn("Could not apply ICE candidate; it will be queued:", error);
        icecandidatebuffer.current.push(candidate);
      }
    } else {
      // Candidates may arrive before the offer/answer remote description.
      icecandidatebuffer.current.push(candidate);
    }
  }

  useEffect(() => {
    if(peerConnection){
      peerConnection.onicecandidate = (event) => {
        if (event.candidate) {
          websocket?.send(JSON.stringify({ type: "ICEcandidate", candidate: event.candidate, userId: dataa.id || dataa.userId }));
        }
      };
      peerConnection.oniceconnectionstatechange = iceconnectionstate;
      // Queued candidates are flushed only after setRemoteDescription succeeds.
    }

  }, [peerConnection, websocket, dataa]);

  useEffect(() => {
    return () => {
      if (intervalRef.current) clearTimeout(intervalRef.current);
      peerConnection?.close();
    };
  }, [peerConnection]);

  const endcallfunction = ()=>{
    if(peerConnection){
      peerConnection.close();
      websocket?.send(JSON.stringify({type:"call-ended",userId: dataa.id || dataa.userId}));
      setperrConnection(null);
      toast({
        title: 'Call ended',
        description: 'The call has ended',
        status: 'success',
        duration: 5000,
        isClosable: true,
      });
      navigate(-1);
    }
  }

  if (!dataa || !["call", "offer"].includes(dataa.type)) return null;

  return (
    <div>
      {state === 0 && <Calling name={dataa.name || "Contact"} mediaStream={mediaStream}/>}
      {state === 1 && <LiveCall peerConnectionRef={peerConnection} mediaStream={mediaStream} endcallfunction={endcallfunction}/>}
    </div>
  )
};

export default Videocall; 