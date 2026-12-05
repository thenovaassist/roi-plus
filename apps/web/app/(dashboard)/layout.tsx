"use client";

import { useState } from "react";
import { Sidebar } from "@/components/layout/sidebar";
import { TopBar } from "@/components/layout/top-bar";
import { RoySidebar } from "@/components/layout/roy-sidebar";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const [royOpen, setRoyOpen] = useState(false);

  return (
    <div className="flex h-screen overflow-hidden">
      <Sidebar />

      <div className="flex flex-1 flex-col overflow-hidden">
        <TopBar
          onToggleRoy={() => setRoyOpen(!royOpen)}
          royOpen={royOpen}
        />

        <main className="flex-1 overflow-y-auto bg-background p-6">
          {children}
        </main>
      </div>

      <RoySidebar
        open={royOpen}
        onClose={() => setRoyOpen(false)}
      />
    </div>
  );
}
