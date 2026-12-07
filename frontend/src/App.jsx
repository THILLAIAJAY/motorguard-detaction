import { useState } from "react";
import { AppShell } from "./components/layout/AppShell";
import { DashboardPage } from "./pages/DashboardPage";

export function App() {
  const [activeTab, setActiveTab] = useState("overview");

  return (
    <AppShell activeTab={activeTab} onSelectTab={setActiveTab}>
      <DashboardPage activeTab={activeTab} />
    </AppShell>
  );
}

export default App;
