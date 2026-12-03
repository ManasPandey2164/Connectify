import { useEffect, useRef, useState, useCallback } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { useRecoilValue } from "recoil";
import { user, websocketstate } from "../../recoil/atom";
import api from "../../lib/api";
import {
  IconSend,
  IconVideo,
  IconPlus,
  IconSearch,
  IconCheck,
  IconChecks,
  IconTrash,
  IconMessage,
} from "@tabler/icons-react";
import {
  Button,
  Input,
  Modal,
  ModalContent,
  ModalHeader,
  ModalBody,
  ModalFooter,
  useDisclosure,
} from "@nextui-org/react";
import { useToast } from "@chakra-ui/react";

interface Participant {
  id: string;
  name: string;
  email: string;
  is_online?: boolean;
}

interface MessageItem {
  id: string;
  conversation_id: string;
  sender_id: string;
  content: string;
  created_at: string;
  edited_at?: string | null;
  deleted_at?: string | null;
  is_mine?: boolean;
  status?: "sent" | "delivered" | "read";
}

interface ConversationItem {
  id: string;
  participant: Participant;
  last_message?: MessageItem | null;
  unread_count: number;
  created_at: string;
  updated_at: string;
}

// Matches ContactItem returned by GET /api/v1/connections/contacts.
// `id` is the relationship row ID; `userId` is the actual contact user ID.
interface ContactItem {
  id: string;
  userId: string;
  name: string;
  email?: string | null;
}

export default function Chat() {
  const { conversationId } = useParams<{ conversationId?: string }>();
  const navigate = useNavigate();
  const currentUser = useRecoilValue(user);
  const webs = useRecoilValue(websocketstate);
  const toast = useToast();

  const [conversations, setConversations] = useState<ConversationItem[]>([]);
  const [activeConversation, setActiveConversation] = useState<ConversationItem | null>(null);
  const [messages, setMessages] = useState<MessageItem[]>([]);
  const [inputText, setInputText] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [isTyping, setIsTyping] = useState(false);
  const [typingContactName, setTypingContactName] = useState<string | null>(null);
  const [contacts, setContacts] = useState<ContactItem[]>([]);
  const [loadingContacts, setLoadingContacts] = useState(false);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [messagesError, setMessagesError] = useState("");

  const { isOpen, onOpen, onOpenChange } = useDisclosure();
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const typingTimeoutRef = useRef<any>(null);
  const deliveredIdsRef = useRef<Set<string>>(new Set());

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  // Fetch all conversations
  const fetchConversations = useCallback(async () => {
    try {
      const res = await api.get("/api/v1/conversations");
      setConversations(Array.isArray(res.data?.conversations) ? res.data.conversations : []);
    } catch (err: any) {
      console.error("Failed to fetch conversations:", err);
      toast({ title: "Could not load conversations", description: err.customMessage || "Please try again.", status: "error", duration: 3000, isClosable: true });
    }
  }, [toast]);

  // Fetch contacts for starting a new chat
  const fetchContacts = async () => {
    setLoadingContacts(true);
    setContacts([]);
    try {
      const res = await api.get("/api/v1/connections/contacts");
      setContacts(Array.isArray(res.data?.contacts) ? res.data.contacts : []);
    } catch (err: any) {
      console.error("Failed to fetch contacts:", err);
      toast({ title: "Could not load contacts", description: err.customMessage || "Please try again.", status: "error", duration: 3000, isClosable: true });
    } finally {
      setLoadingContacts(false);
    }
  };

  useEffect(() => {
    fetchConversations();
  }, [fetchConversations]);

  // Handle active conversation selection
  useEffect(() => {
    setTypingContactName(null);
    clearTimeout(typingTimeoutRef.current);

    if (conversationId) {
      const found = conversations.find((c) => c.id === conversationId);
      if (found) {
        setActiveConversation(found);
      } else {
        // Deep links and newly-created conversations may not be in the list yet.
        let cancelled = false;
        api.get(`/api/v1/conversations/${conversationId}`)
          .then((res) => {
            if (!cancelled && res.data?.id) {
              setActiveConversation(res.data);
              setConversations((prev) => prev.some((item) => item.id === res.data.id)
                ? prev
                : [res.data, ...prev]);
            }
          })
          .catch((err) => {
            if (!cancelled) {
              console.error("Failed to load conversation:", err);
              setActiveConversation(null);
              toast({ title: "Conversation unavailable", description: err.customMessage || "This conversation could not be loaded.", status: "error", duration: 3000, isClosable: true });
            }
          });
        return () => { cancelled = true; };
      }
    } else if (!conversationId && conversations.length > 0) {
      // Default to first conversation on desktop
      setActiveConversation(conversations[0]);
      navigate(`/dashboard/chat/${conversations[0].id}`, { replace: true });
    } else if (!conversationId && conversations.length === 0) {
      setActiveConversation(null);
    }
  }, [conversationId, conversations, navigate, toast]);

  // Query online presence of contacts when websocket connects or conversations change
  useEffect(() => {
    if (webs && webs.readyState === WebSocket.OPEN) {
      webs.send(JSON.stringify({ type: "presence.query" }));
    }
  }, [webs, conversations.length]);

  // Load messages when active conversation changes (not on presence-only updates).
  const activeConversationId = activeConversation?.id;
  useEffect(() => {
    if (!activeConversationId) {
      setMessages([]);
      return;
    }

    let isMounted = true;
    setLoadingMessages(true);
    setMessagesError("");

    api
      .get(`/api/v1/conversations/${activeConversationId}/messages?limit=100`)
      .then((res) => {
        if (isMounted && res.data?.messages) {
          setMessages(res.data.messages);
          setTimeout(scrollToBottom, 100);
        }
      })
      .catch((err) => {
        console.error("Failed to load messages:", err);
        if (isMounted) setMessagesError(err.customMessage || "Could not load messages. Check your connection and retry.");
      })
      .finally(() => {
        if (isMounted) setLoadingMessages(false);
      });

    // Mark as read
    api
      .patch(`/api/v1/conversations/${activeConversationId}/read`)
      .then(() => {
        setConversations((prev) =>
          prev.map((c) =>
            c.id === activeConversationId ? { ...c, unread_count: 0 } : c
          )
        );
      })
      .catch(() => {});

    // Notify backend via WebSocket about read
    if (webs && webs.readyState === WebSocket.OPEN) {
      webs.send(
        JSON.stringify({
          type: "chat.read",
          conversation_id: activeConversationId,
        })
      );
    }

    return () => {
      isMounted = false;
    };
  }, [activeConversationId, webs]);

  // WebSocket message listener for real-time chat & presence
  useEffect(() => {
    if (!webs) return;

    const handleWsMessage = (event: MessageEvent) => {
      try {
        const data = JSON.parse(event.data);

        // 1. New incoming chat message
        if (data.type === "chat.message") {
          const incomingMsg = data.message;
          const isDelivered = deliveredIdsRef.current.has(incomingMsg.id) || incomingMsg.status === "delivered";
          const finalMsg = isDelivered ? { ...incomingMsg, status: "delivered" } : incomingMsg;

          if (activeConversation && data.conversation_id === activeConversation.id) {
            setMessages((prev) => {
              if (prev.some((m) => m.id === finalMsg.id)) return prev;
              return [...prev, finalMsg];
            });
            setTimeout(scrollToBottom, 50);

            // Send read receipt if currently viewing this conversation
            api.patch(`/api/v1/conversations/${activeConversation.id}/read`).catch(() => {});
            if (webs.readyState === WebSocket.OPEN) {
              webs.send(
                JSON.stringify({
                  type: "chat.read",
                  conversation_id: activeConversation.id,
                })
              );
            }
          }

          // Update conversations list preview and unread count
          setConversations((prev) =>
            prev.map((c) => {
              if (c.id === data.conversation_id) {
                const isCurrent = activeConversation?.id === c.id;
                return {
                  ...c,
                  last_message: finalMsg,
                  unread_count: isCurrent ? 0 : c.unread_count + 1,
                  updated_at: finalMsg.created_at,
                };
              }
              return c;
            })
          );
        }

        // 2. Message sent ack from server
        if (data.type === "chat.message_sent") {
          const sentMsg = data.message;
          const isDelivered = deliveredIdsRef.current.has(sentMsg.id) || sentMsg.status === "delivered";
          const finalSent = isDelivered ? { ...sentMsg, status: "delivered" } : sentMsg;

          setMessages((prev) => {
            const idx = prev.findIndex((m) => m.id === finalSent.id);
            if (idx >= 0) {
              const updated = [...prev];
              updated[idx] = { ...updated[idx], ...finalSent };
              return updated;
            }
            return [...prev, finalSent];
          });
          setTimeout(scrollToBottom, 50);
          setConversations((prev) =>
            prev.map((c) =>
              c.id === data.conversation_id
                ? { ...c, last_message: finalSent, updated_at: finalSent.created_at }
                : c
            )
          );
        }

        // A failed WebSocket send must not fail silently or discard the draft.
        if (data.type === "chat.error") {
          if (data.conversation_id === activeConversation?.id) {
            if (typeof data.content === "string" && data.content && !inputText) {
              setInputText(data.content);
            }
            toast({
              title: "Message was not sent",
              description: data.message || "The server could not save this message.",
              status: "error",
              duration: 3500,
              isClosable: true,
            });
          }
        }

        // 3. Message delivered
        if (data.type === "chat.message_delivered") {
          deliveredIdsRef.current.add(data.message_id);
          setMessages((prev) =>
            prev.map((m) =>
              m.id === data.message_id ? { ...m, status: "delivered" } : m
            )
          );
        }

        // 4. Message read by other participant
        if (data.type === "chat.message_read") {
          if (activeConversation && data.conversation_id === activeConversation.id) {
            setMessages((prev) =>
              prev.map((m) =>
                m.is_mine ? { ...m, status: "read" } : m
              )
            );
          }
        }

        // 5. Message deleted
        if (data.type === "chat.message_deleted") {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === data.message_id
                ? { ...m, content: "This message was deleted", deleted_at: new Date().toISOString() }
                : m
            )
          );
        }

        // 6. Typing indicators
        if (data.type === "chat.typing") {
          if (activeConversation && data.conversation_id === activeConversation.id) {
            setTypingContactName(activeConversation.participant.name);
            clearTimeout(typingTimeoutRef.current);
            typingTimeoutRef.current = setTimeout(() => {
              setTypingContactName(null);
            }, 3000);
          }
        }
        if (data.type === "chat.stop_typing") {
          if (activeConversation && data.conversation_id === activeConversation.id) {
            setTypingContactName(null);
            clearTimeout(typingTimeoutRef.current);
          }
        }

        // 7. Presence updates
        if (data.type === "presence.status" && Array.isArray(data.online_user_ids)) {
          const onlineSet = new Set(data.online_user_ids);
          setConversations((prev) =>
            prev.map((c) => ({
              ...c,
              participant: {
                ...c.participant,
                is_online: onlineSet.has(c.participant.id),
              },
            }))
          );
          if (activeConversation) {
            setActiveConversation((prev) =>
              prev
                ? {
                    ...prev,
                    participant: {
                      ...prev.participant,
                      is_online: onlineSet.has(prev.participant.id),
                    },
                  }
                : null
            );
          }
        }

        if (data.type === "presence" && data.user_id) {
          setConversations((prev) =>
            prev.map((c) =>
              c.participant.id === data.user_id
                ? {
                    ...c,
                    participant: {
                      ...c.participant,
                      is_online: data.status === "online",
                    },
                  }
                : c
            )
          );
          if (activeConversation && activeConversation.participant.id === data.user_id) {
            setActiveConversation((prev) =>
              prev
                ? {
                    ...prev,
                    participant: {
                      ...prev.participant,
                      is_online: data.status === "online",
                    },
                  }
                : null
            );
          }
        }
      } catch (e) {
        // Not a chat json event
      }
    };

    webs.addEventListener("message", handleWsMessage);
    return () => {
      webs.removeEventListener("message", handleWsMessage);
    };
  }, [webs, activeConversation, inputText, toast]);

  // Handle typing emissions
  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setInputText(e.target.value);

    if (!activeConversation || !webs || webs.readyState !== WebSocket.OPEN) return;

    if (!isTyping) {
      setIsTyping(true);
      webs.send(
        JSON.stringify({
          type: "chat.typing",
          conversation_id: activeConversation.id,
          recipient_id: activeConversation.participant.id,
        })
      );
    }

    clearTimeout(typingTimeoutRef.current);
    typingTimeoutRef.current = setTimeout(() => {
      setIsTyping(false);
      if (webs.readyState === WebSocket.OPEN) {
        webs.send(
          JSON.stringify({
            type: "chat.stop_typing",
            conversation_id: activeConversation.id,
            recipient_id: activeConversation.participant.id,
          })
        );
      }
    }, 1500);
  };

  // Send message
  const handleSendMessage = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!inputText.trim() || !activeConversation) return;

    const content = inputText.trim();
    setInputText("");
    setIsTyping(false);

    let sentOverWebSocket = false;
    if (webs && webs.readyState === WebSocket.OPEN) {
      try {
        webs.send(JSON.stringify({
          type: "chat.stop_typing",
          conversation_id: activeConversation.id,
          recipient_id: activeConversation.participant.id,
        }));
        webs.send(JSON.stringify({
          type: "chat.message",
          conversation_id: activeConversation.id,
          content,
        }));
        sentOverWebSocket = true;
      } catch (error) {
        console.warn("WebSocket send failed; falling back to REST:", error);
      }
    }

    if (!sentOverWebSocket) {
      // REST fallback also covers a socket closing between readyState and send().
      try {
        const res = await api.post(
          `/api/v1/conversations/${activeConversation.id}/messages`,
          { content }
        );
        if (res.data) {
          const msg = res.data;
          const isDelivered = deliveredIdsRef.current.has(msg.id) || msg.status === "delivered";
          const finalMsg = isDelivered ? { ...msg, status: "delivered" } : msg;
          setMessages((prev) => {
            if (prev.some((m) => m.id === finalMsg.id)) return prev;
            return [...prev, finalMsg];
          });
          setTimeout(scrollToBottom, 50);
        }
      } catch (err: any) {
        setInputText(content);
        toast({
          title: "Failed to send message",
          description: err.customMessage || "An error occurred",
          status: "error",
          duration: 3000,
          isClosable: true,
        });
      }
    }
  };

  // Delete message
  const handleDeleteMessage = async (messageId: string) => {
    try {
      await api.delete(`/api/v1/messages/${messageId}`);
      setMessages((prev) =>
        prev.map((m) =>
          m.id === messageId
            ? { ...m, content: "This message was deleted", deleted_at: new Date().toISOString() }
            : m
        )
      );
      toast({
        title: "Message deleted",
        status: "info",
        duration: 2000,
        isClosable: true,
      });
    } catch (err: any) {
      toast({
        title: "Could not delete message",
        description: err.customMessage || "An error occurred",
        status: "error",
        duration: 3000,
        isClosable: true,
      });
    }
  };

  // Start new conversation with a contact
  const handleStartConversation = async (contactId: string) => {
    try {
      const res = await api.post("/api/v1/conversations", { contact_id: contactId });
      if (res.data) {
        const conv = res.data;
        setConversations((prev) => {
          const exists = prev.some((c) => c.id === conv.id);
          return exists ? prev : [conv, ...prev];
        });
        setActiveConversation(conv);
        navigate(`/dashboard/chat/${conv.id}`);
        onOpenChange();
      }
    } catch (err: any) {
      toast({
        title: "Failed to create conversation",
        description: err.customMessage || "Could not start conversation",
        status: "error",
        duration: 3000,
        isClosable: true,
      });
    }
  };

  // Start video call with participant
  const handleStartCall = () => {
    if (!activeConversation) return;
    navigate("/meeting", {
      state: {
        type: "call",
        id: activeConversation.participant.id,
      },
    });
  };

  const filteredConversations = conversations.filter((c) =>
    (c.participant?.name || "").toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="flex h-full w-full bg-white dark:bg-neutral-900 overflow-hidden">
      {/* LEFT PANEL: Conversations List */}
      <div className="w-full md:w-80 lg:w-96 border-r border-neutral-200 dark:border-neutral-800 flex flex-col h-full bg-slate-50/50 dark:bg-neutral-900/50">
        {/* Header */}
        <div className="p-4 border-b border-neutral-200 dark:border-neutral-800 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <IconMessage className="w-6 h-6 text-cyan-600 dark:text-cyan-400" />
            <h1 className="text-xl font-bold text-neutral-800 dark:text-neutral-100">Chats</h1>
          </div>
          <Button
            size="sm"
            color="primary"
            variant="flat"
            className="bg-cyan-500/10 text-cyan-600 dark:text-cyan-400 font-medium"
            startContent={<IconPlus className="w-4 h-4" />}
            onPress={() => {
              fetchContacts();
              onOpen();
            }}
          >
            New Chat
          </Button>
        </div>

        {/* Search */}
        <div className="p-3 border-b border-neutral-200 dark:border-neutral-800">
          <Input
            size="sm"
            placeholder="Search conversations..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            startContent={<IconSearch className="w-4 h-4 text-neutral-400" />}
            isClearable
            onClear={() => setSearchQuery("")}
            className="w-full"
          />
        </div>

        {/* Conversation List */}
        <div className="flex-1 overflow-y-auto divide-y divide-neutral-100 dark:divide-neutral-800/60">
          {filteredConversations.length === 0 ? (
            <div className="flex flex-col items-center justify-center p-8 text-center text-neutral-500">
              <IconMessage className="w-12 h-12 text-neutral-300 dark:text-neutral-700 mb-2" />
              <p className="font-medium text-sm">No conversations yet</p>
              <p className="text-xs text-neutral-400 mt-1">
                Start a chat with one of your accepted contacts.
              </p>
            </div>
          ) : (
            filteredConversations.map((conv) => {
              const isActive = activeConversation?.id === conv.id;
              const hasUnread = conv.unread_count > 0;
              return (
                <div
                  key={conv.id}
                  onClick={() => {
                    setActiveConversation(conv);
                    navigate(`/dashboard/chat/${conv.id}`);
                  }}
                  className={`flex items-center gap-3 p-3.5 cursor-pointer transition-colors duration-150 ${
                    isActive
                      ? "bg-cyan-100/70 dark:bg-neutral-800 border-l-4 border-cyan-500"
                      : "hover:bg-neutral-100 dark:hover:bg-neutral-800/50"
                  }`}
                >
                  {/* Avatar with Online Dot */}
                  <div className="relative flex-shrink-0">
                    <div className="w-11 h-11 rounded-full bg-cyan-600 text-white font-semibold flex items-center justify-center text-sm shadow-sm">
                      {conv.participant.name.slice(0, 2).toUpperCase()}
                    </div>
                    {conv.participant.is_online && (
                      <span className="absolute bottom-0 right-0 w-3 h-3 bg-green-500 border-2 border-white dark:border-neutral-900 rounded-full"></span>
                    )}
                  </div>

                  {/* Text details */}
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between">
                      <p className="font-semibold text-sm text-neutral-900 dark:text-neutral-100 truncate">
                        {conv.participant.name}
                      </p>
                      {conv.last_message && (
                        <span className="text-[11px] text-neutral-400 flex-shrink-0">
                          {new Date(conv.last_message.created_at).toLocaleTimeString([], {
                            hour: "2-digit",
                            minute: "2-digit",
                          })}
                        </span>
                      )}
                    </div>

                    <div className="flex items-center justify-between mt-0.5">
                      <p
                        className={`text-xs truncate ${
                          hasUnread
                            ? "font-semibold text-neutral-900 dark:text-neutral-200"
                            : "text-neutral-500 dark:text-neutral-400"
                        }`}
                      >
                        {conv.last_message ? (
                          conv.last_message.deleted_at ? (
                            <span className="italic">Message deleted</span>
                          ) : (
                            conv.last_message.content
                          )
                        ) : (
                          <span className="text-neutral-400 italic">No messages yet</span>
                        )}
                      </p>
                      {hasUnread && (
                        <span className="ml-2 bg-cyan-500 text-white text-[10px] font-bold px-1.5 py-0.5 rounded-full min-w-[18px] text-center">
                          {conv.unread_count}
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>

      {/* RIGHT PANEL: Chat History and Input */}
      {activeConversation ? (
        <div className="flex-1 flex flex-col h-full bg-white dark:bg-neutral-900 overflow-hidden">
          {/* Header */}
          <div className="px-6 py-3.5 border-b border-neutral-200 dark:border-neutral-800 flex items-center justify-between bg-white dark:bg-neutral-900 shadow-sm z-10">
            <div className="flex items-center gap-3">
              <div className="relative">
                <div className="w-10 h-10 rounded-full bg-cyan-600 text-white font-semibold flex items-center justify-center text-sm">
                  {activeConversation.participant.name.slice(0, 2).toUpperCase()}
                </div>
                {activeConversation.participant.is_online && (
                  <span className="absolute bottom-0 right-0 w-2.5 h-2.5 bg-green-500 border-2 border-white dark:border-neutral-900 rounded-full"></span>
                )}
              </div>
              <div>
                <h2 className="font-semibold text-base text-neutral-900 dark:text-neutral-100">
                  {activeConversation.participant.name}
                </h2>
                <p className="text-xs text-neutral-400">
                  {activeConversation.participant.is_online ? (
                    <span className="text-green-500 font-medium">Online</span>
                  ) : (
                    "Offline"
                  )}
                </p>
              </div>
            </div>

            {/* Actions */}
            <div className="flex items-center gap-2">
              <Button
                color="primary"
                variant="flat"
                size="sm"
                className="bg-cyan-500/10 text-cyan-600 dark:text-cyan-400 font-medium"
                startContent={<IconVideo className="w-4 h-4" />}
                onPress={handleStartCall}
              >
                Start Video Call
              </Button>
            </div>
          </div>

          {/* Messages Area */}
          <div className="flex-1 p-6 overflow-y-auto space-y-3 bg-neutral-50/50 dark:bg-neutral-950/30">
            {loadingMessages ? (
              <div className="flex justify-center items-center h-full">
                <div className="w-8 h-8 border-4 border-cyan-500 border-t-transparent rounded-full animate-spin"></div>
              </div>
            ) : messagesError ? (
              <div className="flex h-full flex-col items-center justify-center gap-3 text-center">
                <p className="text-sm text-red-500">{messagesError}</p>
                <Button size="sm" color="primary" variant="flat" onPress={() => {
                  if (!activeConversationId) return;
                  setLoadingMessages(true);
                  setMessagesError("");
                  api.get(`/api/v1/conversations/${activeConversationId}/messages?limit=100`)
                    .then((res) => setMessages(Array.isArray(res.data?.messages) ? res.data.messages : []))
                    .catch((err: any) => setMessagesError(err.customMessage || "Could not load messages."))
                    .finally(() => setLoadingMessages(false));
                }}>Retry loading messages</Button>
              </div>
            ) : messages.length === 0 ? (
              <div className="flex flex-col items-center justify-center h-full text-center text-neutral-400">
                <IconMessage className="w-12 h-12 text-neutral-300 dark:text-neutral-700 mb-2" />
                <p className="font-medium text-sm">Say hello to {activeConversation.participant.name}!</p>
                <p className="text-xs mt-1">Your messages are persistent and delivered in real time.</p>
              </div>
            ) : (
              messages.map((msg) => {
                const isMe = msg.sender_id === currentUser.id || msg.is_mine;
                const isDeleted = Boolean(msg.deleted_at);

                return (
                  <div
                    key={msg.id}
                    className={`flex flex-col group ${isMe ? "items-end" : "items-start"}`}
                  >
                    <div className="flex items-center gap-1.5 max-w-[80%] md:max-w-[70%]">
                      {isMe && !isDeleted && (
                        <button
                          onClick={() => handleDeleteMessage(msg.id)}
                          title="Delete message"
                          className="opacity-0 group-hover:opacity-100 p-1 text-neutral-400 hover:text-red-500 transition-opacity"
                        >
                          <IconTrash className="w-3.5 h-3.5" />
                        </button>
                      )}

                      <div
                        className={`rounded-2xl px-4 py-2 text-sm shadow-sm ${
                          isMe
                            ? "bg-cyan-600 text-white rounded-br-xs"
                            : "bg-white dark:bg-neutral-800 text-neutral-900 dark:text-neutral-100 border border-neutral-200/70 dark:border-neutral-700/60 rounded-bl-xs"
                        }`}
                      >
                        <p className={isDeleted ? "italic opacity-80" : "break-words"}>
                          {isDeleted ? "This message was deleted" : msg.content}
                        </p>
                        <div
                          className={`flex items-center justify-end gap-1 mt-1 text-[10px] ${
                            isMe ? "text-cyan-100" : "text-neutral-400"
                          }`}
                        >
                          <span>
                            {new Date(msg.created_at).toLocaleTimeString([], {
                              hour: "2-digit",
                              minute: "2-digit",
                            })}
                          </span>
                          {isMe && !isDeleted && (
                            <span>
                              {msg.status === "read" ? (
                                <IconChecks className="w-3.5 h-3.5 text-cyan-200" />
                              ) : msg.status === "delivered" ? (
                                <IconChecks className="w-3.5 h-3.5 text-cyan-100" />
                              ) : (
                                <IconCheck className="w-3 h-3 text-cyan-100" />
                              )}
                            </span>
                          )}
                        </div>
                      </div>
                    </div>
                  </div>
                );
              })
            )}

            {/* Typing indicator */}
            {typingContactName && (
              <div className="flex items-center gap-2 text-xs text-neutral-400 italic py-1">
                <span className="flex gap-1">
                  <span className="w-1.5 h-1.5 bg-neutral-400 rounded-full animate-bounce"></span>
                  <span className="w-1.5 h-1.5 bg-neutral-400 rounded-full animate-bounce [animation-delay:0.2s]"></span>
                  <span className="w-1.5 h-1.5 bg-neutral-400 rounded-full animate-bounce [animation-delay:0.4s]"></span>
                </span>
                {typingContactName} is typing...
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          {/* Message Input Bar */}
          <form
            onSubmit={handleSendMessage}
            className="p-4 border-t border-neutral-200 dark:border-neutral-800 bg-white dark:bg-neutral-900 flex items-center gap-3"
          >
            <Input
              size="md"
              placeholder="Type a message..."
              value={inputText}
              onChange={handleInputChange}
              className="flex-1"
            />
            <Button
              isIconOnly
              type="submit"
              color="primary"
              className="bg-cyan-600 hover:bg-cyan-700 text-white shadow-md flex-shrink-0"
              disabled={!inputText.trim()}
            >
              <IconSend className="w-4 h-4" />
            </Button>
          </form>
        </div>
      ) : (
        <div className="hidden md:flex flex-1 flex-col items-center justify-center text-center p-8 text-neutral-400 bg-neutral-50/30 dark:bg-neutral-900">
          <div className="w-16 h-16 rounded-full bg-cyan-100 dark:bg-neutral-800 flex items-center justify-center text-cyan-600 dark:text-cyan-400 mb-4">
            <IconMessage className="w-8 h-8" />
          </div>
          <h2 className="text-lg font-semibold text-neutral-800 dark:text-neutral-200">
            Select a conversation
          </h2>
          <p className="text-sm text-neutral-400 mt-1 max-w-sm">
            Choose an existing chat from the left panel or click "New Chat" to message any of your accepted contacts.
          </p>
        </div>
      )}

      {/* START NEW CHAT MODAL */}
      <Modal isOpen={isOpen} onOpenChange={onOpenChange}>
        <ModalContent>
          {(onClose) => (
            <>
              <ModalHeader className="flex flex-col gap-1">New Conversation</ModalHeader>
              <ModalBody>
                <p className="text-xs text-neutral-500 mb-2">
                  Select an accepted contact to open or start a one-to-one conversation:
                </p>
                <div className="max-h-64 overflow-y-auto divide-y divide-neutral-200 dark:divide-neutral-800">
                  {loadingContacts ? (
                    <div className="p-6 text-center text-neutral-400 text-sm">Loading contacts…</div>
                  ) : contacts.length === 0 ? (
                    <div className="p-6 text-center text-neutral-400 text-sm">
                      No accepted contacts found. Add contacts first to start messaging.
                    </div>
                  ) : (
                    contacts.map((c) => (
                      <div
                        key={c.id}
                        onClick={() => handleStartConversation(c.userId)}
                        className="flex items-center gap-3 p-3 hover:bg-neutral-100 dark:hover:bg-neutral-800 rounded-lg cursor-pointer transition"
                      >
                        <div className="w-9 h-9 rounded-full bg-cyan-600 text-white font-semibold flex items-center justify-center text-xs">
                          {(c.name || "?").slice(0, 2).toUpperCase()}
                        </div>
                        <div className="flex-1 min-w-0">
                          <p className="text-sm font-semibold text-neutral-800 dark:text-neutral-200 truncate">
                            {c.name}
                          </p>
                          <p className="text-xs text-neutral-400 truncate">{c.email || ""}</p>
                        </div>
                        <Button size="sm" variant="light" color="primary">
                          Chat
                        </Button>
                      </div>
                    ))
                  )}
                </div>
              </ModalBody>
              <ModalFooter>
                <Button color="danger" variant="light" onPress={onClose}>
                  Cancel
                </Button>
              </ModalFooter>
            </>
          )}
        </ModalContent>
      </Modal>
    </div>
  );
}

