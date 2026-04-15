"use client";

import { useState } from "react";
import { Sidebar } from "@/components/layout/sidebar";
import { TopBar } from "@/components/layout/top-bar";
import { JarvisSidebar } from "@/components/layout/jarvis-sidebar";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const [jarvisOpen, setJarvisOpen] = useState(false);

  return (
    <div className="flex h-screen overflow-hidden">
      <Sidebar />

      <div className="flex flex-1 flex-col overflow-hidden">
        <TopBar
          onToggleJarvis={() => setJarvisOpen(!jarvisOpen)}
          jarvisOpen={jarvisOpen}
        />

        <main className="flex-1 overflow-y-auto bg-background p-6">
          {children}
        </main>
      </div>

      <JarvisSidebar
        open={jarvisOpen}
        onClose={() => setJarvisOpen(false)}
      />
    </div>
  );
}
