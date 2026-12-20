import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  CheckCheck,
  Hash,
  LogOut,
  MessageCircle,
  Plus,
  Send,
  UserPlus,
  Users,
  Wifi,
  WifiOff,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiRequest, buildWsUrl } from "../services/api";

export default function ChatPage() {
  const { user, token, login, register, logout } = useAuth();
  const [authMode, setAuthMode] = useState("login");
  const [authForm, setAuthForm] = useState({
    username: "",
    email: "",
    displayName: "",
    password: "",
  });
  const [authError, setAuthError] = useState("");
  const [authBusy, setAuthBusy] = useState(false);

  const [conversations, setConversations] = useState([]);
  const [availableGroups, setAvailableGroups] = useState([]);
  const [users, setUsers] = useState([]);
  const [onlineIds, setOnlineIds] = useState(new Set());
  const [selectedConvId, setSelectedConvId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState("");
  const [newGroupName, setNewGroupName] = useState("");
  const [wsStatus, setWsStatus] = useState("disconnected");
  const [chatError, setChatError] = useState("");
  const [pipelineStats, setPipelineStats] = useState(null);

  const wsRef = useRef(null);
  const bottomRef = useRef(null);

  const loadDirectoryAndConvs = useCallback(async () => {
    if (!token) return;
    try {
      const [convData, userData, pStats] = await Promise.all([
        apiRequest("/api/conversations"),
        apiRequest("/api/users"),
        apiRequest("/api/chat/pipeline/stats"),
      ]);
      const convList = convData.conversations || [];
      setConversations(convList);
      setAvailableGroups(convData.available_groups || []);
      setUsers(userData.users || []);
      setPipelineStats(pStats);

      const onlineSet = new Set(
        (userData.users || []).filter((u) => u.is_online).map((u) => u.id)
      );
      setOnlineIds(onlineSet);

      if (!selectedConvId && convList.length > 0) {
        setSelectedConvId(convList[0].id);
      }
    } catch (err) {
      setChatError(err.message);
    }
  }, [token, selectedConvId]);

  const loadMessages = useCallback(
    async (convId) => {
      if (!token || !convId) return;
      try {
        const data = await apiRequest(`/api/conversations/${convId}/messages`);
        setMessages(data.messages || []);
        setChatError("");
      } catch (err) {
        setChatError(err.message);
      }
    },
    [token]
  );

  useEffect(() => {
    loadDirectoryAndConvs();
  }, [loadDirectoryAndConvs]);

  useEffect(() => {
    if (selectedConvId) {
      loadMessages(selectedConvId);
    }
  }, [selectedConvId, loadMessages]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  // WebSocket Lifecycle
  useEffect(() => {
    if (!token || !user) {
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
      setWsStatus("disconnected");
      return;
    }

    setWsStatus("connecting");
    const ws = new WebSocket(buildWsUrl("/ws/chat", token));
    wsRef.current = ws;

    ws.onopen = () => {
      setWsStatus("connected");
    };

    ws.onmessage = (event) => {
      try {
        const frame = JSON.parse(event.data);
        if (frame.type === "presence_update") {
          setOnlineIds(new Set(frame.online_user_ids || []));
          loadDirectoryAndConvs();
        } else if (frame.type === "chat_message") {
          const msg = frame.message;
          setMessages((prev) => {
            if (msg.conversation_id !== selectedConvId) return prev;
            if (prev.some((m) => m.message_uuid === msg.message_uuid)) return prev;
            return [...prev, msg];
          });
          apiRequest("/api/chat/pipeline/stats").then(setPipelineStats).catch(() => {});
        } else if (frame.type === "error") {
          setChatError(frame.detail || "WebSocket error");
        }
      } catch {
        // ignore malformed frames
      }
    };

    ws.onclose = () => {
      setWsStatus("disconnected");
    };

    ws.onerror = () => {
      setWsStatus("error");
    };

    return () => {
      ws.close();
      wsRef.current = null;
    };
  }, [token, user, selectedConvId, loadDirectoryAndConvs]);

  const handleAuthSubmit = async (e) => {
    e.preventDefault();
    setAuthError("");
    setAuthBusy(true);
    try {
      if (authMode === "login") {
        await login(authForm.username, authForm.password);
      } else {
        await register(
          authForm.username,
          authForm.email,
          authForm.displayName,
          authForm.password
        );
      }
    } catch (err) {
      setAuthError(err.message);
    } finally {
      setAuthBusy(false);
    }
  };

  const handleSend = async (e) => {
    e.preventDefault();
    if (!draft.trim() || !selectedConvId) return;
    const text = draft.trim();
    setDraft("");
    setChatError("");

    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(
        JSON.stringify({
          type: "chat_message",
          conversation_id: selectedConvId,
          content: text,
        })
      );
    } else {
      try {
        const res = await apiRequest(`/api/conversations/${selectedConvId}/messages`, {
          method: "POST",
          body: JSON.stringify({ content: text }),
        });
        setMessages((prev) => [...prev, res.message]);
      } catch (err) {
        setChatError(err.message);
      }
    }
  };

  const handleStartPrivate = async (targetUserId) => {
    try {
      const data = await apiRequest("/api/conversations/private", {
        method: "POST",
        body: JSON.stringify({ target_user_id: targetUserId }),
      });
      await loadDirectoryAndConvs();
      setSelectedConvId(data.conversation.id);
    } catch (err) {
      setChatError(err.message);
    }
  };

  const handleCreateGroup = async (e) => {
    e.preventDefault();
    if (!newGroupName.trim()) return;
    try {
      const data = await apiRequest("/api/conversations/group", {
        method: "POST",
        body: JSON.stringify({ name: newGroupName.trim(), member_ids: [] }),
      });
      setNewGroupName("");
      await loadDirectoryAndConvs();
      setSelectedConvId(data.conversation.id);
    } catch (err) {
      setChatError(err.message);
    }
  };

  const handleJoinGroup = async (groupId) => {
    try {
      await apiRequest(`/api/conversations/${groupId}/join`, { method: "POST" });
      await loadDirectoryAndConvs();
      setSelectedConvId(groupId);
    } catch (err) {
      setChatError(err.message);
    }
  };

  const activeConv = useMemo(
    () => conversations.find((c) => c.id === selectedConvId) || null,
    [conversations, selectedConvId]
  );

  const joinableGroups = useMemo(() => {
    const myIds = new Set(conversations.map((c) => c.id));
    return availableGroups.filter((g) => !myIds.has(g.id));
  }, [conversations, availableGroups]);

  if (!user) {
    return (
      <div className="max-w-md mx-auto mt-8 imcs-card p-6 space-y-5">
        <div>
          <h3 className="text-lg font-bold text-imcs-dark dark:text-white">
            {authMode === "login" ? "Sign in to IMCS Chat" : "Create an IMCS Account"}
          </h3>
          <p className="text-xs text-imcs-muted dark:text-slate-400 mt-1">
            Open multiple browser tabs with different accounts to test live multi-user WebSocket
            communication.
          </p>
        </div>

        <div className="grid grid-cols-2 gap-2 p-1 rounded-xl bg-imcs-bg dark:bg-slate-800">
          <button
            type="button"
            onClick={() => setAuthMode("login")}
            className={`py-2 rounded-lg text-xs font-semibold transition-colors ${
              authMode === "login"
                ? "bg-white dark:bg-slate-700 text-imcs-dark dark:text-white shadow-sm"
                : "text-imcs-muted"
            }`}
          >
            Login
          </button>
          <button
            type="button"
            onClick={() => setAuthMode("register")}
            className={`py-2 rounded-lg text-xs font-semibold transition-colors ${
              authMode === "register"
                ? "bg-white dark:bg-slate-700 text-imcs-dark dark:text-white shadow-sm"
                : "text-imcs-muted"
            }`}
          >
            Register
          </button>
        </div>

        <form onSubmit={handleAuthSubmit} className="space-y-3">
          <div>
            <label className="text-xs font-medium text-imcs-muted">Username</label>
            <input
              className="imcs-input mt-1"
              placeholder="e.g. alice"
              value={authForm.username}
              onChange={(e) => setAuthForm({ ...authForm, username: e.target.value })}
              required
            />
          </div>
          {authMode === "register" && (
            <>
              <div>
                <label className="text-xs font-medium text-imcs-muted">Email</label>
                <input
                  type="email"
                  className="imcs-input mt-1"
                  placeholder="alice@university.edu"
                  value={authForm.email}
                  onChange={(e) => setAuthForm({ ...authForm, email: e.target.value })}
                  required
                />
              </div>
              <div>
                <label className="text-xs font-medium text-imcs-muted">Display Name</label>
                <input
                  className="imcs-input mt-1"
                  placeholder="Alice Rahman"
                  value={authForm.displayName}
                  onChange={(e) => setAuthForm({ ...authForm, displayName: e.target.value })}
                  required
                />
              </div>
            </>
          )}
          <div>
            <label className="text-xs font-medium text-imcs-muted">Password</label>
            <input
              type="password"
              className="imcs-input mt-1"
              placeholder="Minimum 6 characters"
              value={authForm.password}
              onChange={(e) => setAuthForm({ ...authForm, password: e.target.value })}
              required
            />
          </div>

          {authError && (
            <p className="text-xs text-rose-600 bg-rose-50 dark:bg-rose-950/40 p-2.5 rounded-xl">
              {authError}
            </p>
          )}

          <button type="submit" disabled={authBusy} className="imcs-btn-primary w-full">
            {authBusy ? "Authenticating..." : authMode === "login" ? "Login" : "Create Account"}
          </button>
        </form>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 h-[calc(100vh-8.5rem)]">
      {/* Left Sidebar: Conversations & Users */}
      <div className="lg:col-span-4 xl:col-span-3 imcs-card flex flex-col overflow-hidden">
        <div className="p-4 border-b border-imcs-border dark:border-slate-800 flex items-center justify-between">
          <div>
            <p className="text-sm font-semibold text-imcs-dark dark:text-white">
              {user.display_name}
            </p>
            <div className="flex items-center gap-1.5 text-xs text-imcs-muted mt-0.5">
              {wsStatus === "connected" ? (
                <Wifi className="w-3.5 h-3.5 text-emerald-500" />
              ) : (
                <WifiOff className="w-3.5 h-3.5 text-amber-500" />
              )}
              <span className="capitalize">WS: {wsStatus}</span>
            </div>
          </div>
          <button
            type="button"
            onClick={logout}
            className="imcs-btn-secondary px-2.5 py-1.5 text-xs"
            title="Disconnect & logout"
          >
            <LogOut className="w-3.5 h-3.5" />
            Exit
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-3 space-y-4">
          {/* Active Conversations */}
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-imcs-muted px-2 mb-2">
              Conversations
            </p>
            <div className="space-y-1">
              {conversations.map((c) => (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => setSelectedConvId(c.id)}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-xl text-left text-sm transition-colors ${
                    c.id === selectedConvId
                      ? "bg-imcs-green text-white"
                      : "hover:bg-imcs-bg dark:hover:bg-slate-800 text-imcs-dark dark:text-slate-200"
                  }`}
                >
                  <span className="flex items-center gap-2 truncate">
                    {c.conv_type === "private" ? (
                      <MessageCircle className="w-4 h-4 shrink-0" />
                    ) : (
                      <Hash className="w-4 h-4 shrink-0" />
                    )}
                    <span className="truncate font-medium">{c.name}</span>
                  </span>
                  <span className="text-[10px] uppercase opacity-75">{c.conv_type}</span>
                </button>
              ))}
            </div>
          </div>

          {/* Create Group */}
          <form onSubmit={handleCreateGroup} className="px-1 space-y-2">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-imcs-muted px-1">
              New Group Room
            </p>
            <div className="flex gap-1.5">
              <input
                className="imcs-input py-1.5 text-xs"
                placeholder="Room name..."
                value={newGroupName}
                onChange={(e) => setNewGroupName(e.target.value)}
              />
              <button type="submit" className="imcs-btn-primary px-2.5 py-1.5" title="Create group">
                <Plus className="w-4 h-4" />
              </button>
            </div>
          </form>

          {/* Joinable Groups */}
          {joinableGroups.length > 0 && (
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-imcs-muted px-2 mb-2">
                Discoverable Groups
              </p>
              <div className="space-y-1">
                {joinableGroups.map((g) => (
                  <div
                    key={g.id}
                    className="flex items-center justify-between px-3 py-2 rounded-xl bg-imcs-bg/60 dark:bg-slate-800/40 text-xs"
                  >
                    <span className="truncate font-medium">{g.name}</span>
                    <button
                      type="button"
                      onClick={() => handleJoinGroup(g.id)}
                      className="text-imcs-green font-semibold hover:underline"
                    >
                      Join
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Users Directory */}
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-imcs-muted px-2 mb-2 flex items-center gap-1.5">
              <Users className="w-3.5 h-3.5" />
              Peers ({users.filter((u) => u.id !== user.id).length})
            </p>
            <div className="space-y-1">
              {users
                .filter((u) => u.id !== user.id)
                .map((peer) => {
                  const online = onlineIds.has(peer.id) || peer.is_online;
                  return (
                    <button
                      key={peer.id}
                      type="button"
                      onClick={() => handleStartPrivate(peer.id)}
                      className="w-full flex items-center justify-between px-3 py-2 rounded-xl hover:bg-imcs-bg dark:hover:bg-slate-800 text-xs transition-colors"
                    >
                      <span className="flex items-center gap-2 truncate">
                        <span
                          className={`w-2 h-2 rounded-full ${
                            online ? "bg-emerald-500" : "bg-slate-400"
                          }`}
                        />
                        <span className="font-medium truncate">@{peer.username}</span>
                      </span>
                      <UserPlus className="w-3.5 h-3.5 text-imcs-muted" />
                    </button>
                  );
                })}
            </div>
          </div>
        </div>
      </div>

      {/* Main Message Area */}
      <div className="lg:col-span-8 xl:col-span-9 imcs-card flex flex-col overflow-hidden">
        <div className="p-4 border-b border-imcs-border dark:border-slate-800 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="font-semibold text-imcs-dark dark:text-white">
              {activeConv ? activeConv.name : "Select a Conversation"}
            </h3>
            <p className="text-xs text-imcs-muted">
              {activeConv
                ? `${activeConv.conv_type.toUpperCase()} • ${activeConv.members.length} member(s)`
                : "Choose a channel or click a peer to start messaging"}
            </p>
          </div>
          {pipelineStats && (
            <div className="flex items-center gap-3 text-xs font-mono bg-imcs-bg dark:bg-slate-800 px-3 py-1.5 rounded-xl">
              <span>
                Queue: {pipelineStats.current_size}/{pipelineStats.capacity}
              </span>
              <span>Workers: {pipelineStats.worker_count}</span>
              <span>Processed: {pipelineStats.total_processed}</span>
            </div>
          )}
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-3 bg-imcs-bg/30 dark:bg-slate-950/30">
          {messages.length === 0 ? (
            <div className="h-full flex items-center justify-center text-sm text-imcs-muted">
              No messages in this conversation yet. Send one below!
            </div>
          ) : (
            messages.map((m) => {
              const mine = m.sender_id === user.id;
              return (
                <div key={m.message_uuid} className={`flex ${mine ? "justify-end" : "justify-start"}`}>
                  <div
                    className={`max-w-[78%] rounded-2xl px-4 py-2.5 shadow-sm ${
                      mine
                        ? "bg-imcs-green text-white"
                        : "bg-white dark:bg-slate-800 border border-imcs-border dark:border-slate-700 text-imcs-dark dark:text-slate-100"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-4 text-[11px] opacity-80 mb-1">
                      <span className="font-semibold">@{m.sender_username}</span>
                      <span className="font-mono">
                        {new Date(m.created_at).toLocaleTimeString()}
                      </span>
                    </div>
                    <p className="text-sm whitespace-pre-wrap break-words">{m.content}</p>
                    <div className="flex items-center justify-end gap-2 mt-1.5 text-[10px] opacity-80 font-mono">
                      <span>{m.worker_thread || "worker"}</span>
                      <span>• {m.delivery_ms?.toFixed(2)} ms</span>
                      <CheckCheck className="w-3 h-3" />
                    </div>
                  </div>
                </div>
              );
            })
          )}
          <div ref={bottomRef} />
        </div>

        {chatError && (
          <div className="px-4 py-2 bg-rose-50 dark:bg-rose-950/40 text-rose-600 text-xs border-t border-rose-200 dark:border-rose-900">
            {chatError}
          </div>
        )}

        <form
          onSubmit={handleSend}
          className="p-3 border-t border-imcs-border dark:border-slate-800 flex items-center gap-2 bg-white dark:bg-slate-900"
        >
          <input
            className="imcs-input"
            placeholder={
              activeConv
                ? `Message ${activeConv.name} (processed via bounded worker queue)...`
                : "Select a conversation first"
            }
            disabled={!activeConv}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
          />
          <button
            type="submit"
            disabled={!activeConv || !draft.trim()}
            className="imcs-btn-primary shrink-0"
          >
            <Send className="w-4 h-4" />
            Send
          </button>
        </form>
      </div>
    </div>
  );
}
