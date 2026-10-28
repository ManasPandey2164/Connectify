import { Button } from "@nextui-org/react";
import { motion } from "framer-motion";
import { useEffect, useState } from "react";
import { IconClock } from '@tabler/icons-react';
import { useToast } from "@chakra-ui/react";
import api from "../../lib/api";

export default function Request() {
  const [active, setActive] = useState<"incoming" | "outgoing">("incoming");

  return (
    <div className="bg-white h-full rounded-lg shadow-lg">
      <div className="relative h-20 border-b-4 border-b-cyan-500">
        <div className="flex justify-between items-center h-20">
          <motion.div
            className="absolute top-0 left-0 w-1/2 h-full bg-cyan-500 z-10"
            initial={false}
            animate={active === "incoming" ? { x: 0 } : { x: "100%" }}
            transition={{ duration: 0.3, ease: "easeInOut" }}
          />

          <div className="relative z-10 w-full flex justify-between">
            <Button
              onClick={() => setActive("incoming")}
              className={`bg-transparent rounded-none p-10 pl-20 pr-20 text-xl font-bold ${
                active === "incoming" ? "text-white" : "text-gray-400"
              }`}
            >
              Incoming
            </Button>
            <Button
              onClick={() => setActive("outgoing")}
              className={`bg-transparent rounded-none p-10 pl-20 pr-20 text-xl font-bold ${
                active === "outgoing" ? "text-white" : "text-gray-400"
              }`}
            >
              Outgoing
            </Button>
          </div>
        </div>
      </div>
      {active === "incoming" ? <Incoming /> : <Outgoing />}
    </div>
  );
}

function Incoming() {
  const [contacts, setContacts] = useState<any[]>([]);
  const toast = useToast();

  function fetchIncoming() {
    api.get('/api/request/incoming')
      .then((res) => {
        setContacts(res.data.contacts || []);
      })
      .catch((err) => {
        toast({
          title: "Failed to fetch incoming requests",
          description: err.customMessage || "Network error",
          status: "error",
          duration: 3000,
          isClosable: true,
        });
      });
  }

  useEffect(() => {
    fetchIncoming();
  }, []);

  function Accept(contact_id: string) {
    api.post('/api/request/accept', { contact_id })
      .then((res) => {
        toast({
          title: "Request Accepted",
          description: res.data?.message || "Contact added",
          status: "success",
          duration: 3000,
          isClosable: true,
        });
        fetchIncoming();
      })
      .catch((err) => {
        toast({
          title: "Request Accept Failed",
          description: err.response?.data?.message || err.customMessage || "Error",
          status: "error",
          duration: 3000,
          isClosable: true,
        });
      });
  }

  function Reject(contact_id: string) {
    api.post('/api/request/reject', { contact_id })
      .then((res) => {
        toast({
          title: "Request Rejected",
          description: res.data?.message || "Request rejected",
          status: "info",
          duration: 3000,
          isClosable: true,
        });
        fetchIncoming();
      })
      .catch((err) => {
        toast({
          title: "Request Reject Failed",
          description: err.response?.data?.message || err.customMessage || "Error",
          status: "error",
          duration: 3000,
          isClosable: true,
        });
      });
  }

  return (
    <div className="h-full w-full flex flex-col p-4">
      {!contacts || contacts.length === 0 ? (
        <div className="flex justify-center items-center pt-10 font-bold text-2xl text-gray-400">
          <div>No Incoming Requests</div>
        </div>
      ) : (
        <div className="flex flex-col gap-2">
          {contacts.map((contact: any) => (
            <div
              key={contact._id || contact.id}
              className="flex justify-between items-center bg-gray-100 dark:bg-gray-800 rounded-lg p-4 shadow-sm"
            >
              <div>
                <h1 className="font-semibold text-gray-800">{contact.name}</h1>
                <p className="text-sm text-gray-500">{contact.email}</p>
              </div>
              <div className="flex items-center gap-3">
                <Button
                  onClick={() => Reject(contact.id || contact._id)}
                  size="sm"
                  color="danger"
                  className="font-medium"
                >
                  Reject
                </Button>
                <Button
                  onClick={() => Accept(contact.id || contact._id)}
                  size="sm"
                  color="success"
                  className="font-medium text-white"
                >
                  Accept
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function Outgoing() {
  const [contacts, setContacts] = useState<any[]>([]);
  const toast = useToast();

  function fetchOutgoing() {
    api.get('/api/request/outgoing')
      .then((res) => {
        setContacts(res.data.contacts || []);
      })
      .catch((err) => {
        toast({
          title: "Failed to fetch outgoing requests",
          description: err.customMessage || "Network error",
          status: "error",
          duration: 3000,
          isClosable: true,
        });
      });
  }

  useEffect(() => {
    fetchOutgoing();
  }, []);

  function Cancel(contact_id: string) {
    api.post('/api/request/cancle', { contact_id })
      .then((res) => {
        toast({
          title: "Request Cancelled",
          description: res.data?.message || "Request cancelled",
          status: "info",
          duration: 3000,
          isClosable: true,
        });
        fetchOutgoing();
      })
      .catch((err) => {
        toast({
          title: "Request Cancel Failed",
          description: err.response?.data?.message || err.customMessage || "Error",
          status: "error",
          duration: 3000,
          isClosable: true,
        });
      });
  }

  return (
    <div className="h-full w-full flex flex-col p-4">
      {!contacts || contacts.length === 0 ? (
        <div className="flex justify-center items-center pt-10 font-bold text-2xl text-gray-400">
          <div>No Outgoing Requests</div>
        </div>
      ) : (
        <div className="flex flex-col gap-2">
          {contacts.map((contact: any) => (
            <div
              key={contact._id || contact.id}
              className="flex justify-between items-center bg-gray-100 dark:bg-gray-800 rounded-lg p-4 shadow-sm"
            >
              <div>
                <h1 className="font-semibold text-gray-800">{contact.name}</h1>
                <p className="text-sm text-gray-500">{contact.email}</p>
              </div>
              <div className="flex items-center gap-3">
                <div className="flex items-center gap-1 text-amber-600 bg-amber-50 px-2 py-1 rounded text-sm font-medium">
                  <IconClock size={16} />
                  <span>Pending</span>
                </div>
                <Button
                  onClick={() => Cancel(contact.id || contact._id)}
                  size="sm"
                  variant="bordered"
                  color="danger"
                >
                  Cancel
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}