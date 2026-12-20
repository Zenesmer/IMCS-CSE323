import React, { useCallback, useEffect, useState } from "react";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";
import DashboardLayout from "./layouts/DashboardLayout";
import AnalyticsPage from "./pages/AnalyticsPage";
import ChatPage from "./pages/ChatPage";
import DeadlockPage from "./pages/DeadlockPage";
import DocsPage from "./pages/DocsPage";
import MonitoringPage from "./pages/MonitoringPage";
import OverviewPage from "./pages/OverviewPage";
import ProducerConsumerPage from "./pages/ProducerConsumerPage";
import SettingsPage from "./pages/SettingsPage";
import SynchronizationPage from "./pages/SynchronizationPage";
import ThreadManagementPage from "./pages/ThreadManagementPage";
import { apiRequest, buildWsUrl } from "./services/api";

function AppContent() {
  const [activePage, setActivePage] = useState("overview");
  const [health, setHealth] = useState(null);
  const [events, setEvents] = useState([]);
  const { user } = useAuth();

  const refreshSystem = useCallback(async () => {
    try {
      const [h, ev] = await Promise.all([
        apiRequest("/api/health"),
        apiRequest("/api/events/recent?limit=30"),
      ]);
      setHealth(h);
      setEvents(ev.events || []);
    } catch {
      setHealth({ status: "offline" });
    }
  }, []);

  useEffect(() => {
    refreshSystem();
    const timer = setInterval(refreshSystem, 3000);

    let ws;
    try {
      ws = new WebSocket(buildWsUrl("/ws/events"));
      ws.onmessage = (msg) => {
        try {
          const frame = JSON.parse(msg.data);
          if (frame.type === "system_event" && frame.event) {
            setEvents((prev) => {
              if (prev.some((e) => e.id === frame.event.id)) return prev;
              return [...prev.slice(-49), frame.event];
            });
          }
        } catch {
          // ignore
        }
      };
    } catch {
      // ignore ws errors
    }

    return () => {
      clearInterval(timer);
      if (ws) ws.close();
    };
  }, [refreshSystem]);

  const renderPage = () => {
    switch (activePage) {
      case "overview":
        return (
          <OverviewPage
            health={health}
            events={events}
            onRefresh={refreshSystem}
            onNavigate={setActivePage}
          />
        );
      case "chat":
        return <ChatPage />;
      case "settings":
        return <SettingsPage health={health} onRefresh={refreshSystem} />;
      case "threads":
        return <ThreadManagementPage />;
      case "producer-consumer":
        return <ProducerConsumerPage />;
      case "synchronization":
        return <SynchronizationPage />;
      case "deadlock":
        return <DeadlockPage />;
      case "monitoring":
        return <MonitoringPage />;
      case "analytics":
        return <AnalyticsPage />;
      case "docs":
        return <DocsPage onNavigate={setActivePage} />;
      default:
        return null;
    }
  };

  return (
    <DashboardLayout
      activePage={activePage}
      onNavigate={setActivePage}
      health={health}
      currentUser={user}
    >
      {renderPage()}
    </DashboardLayout>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <AppContent />
      </AuthProvider>
    </ThemeProvider>
  );
}
