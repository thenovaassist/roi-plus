"use client";

import { useTheme } from "next-themes";
import { Moon, Sun, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { UserMenu } from "@/components/layout/user-menu";

interface TopBarProps {
  onToggleJarvis: () => void;
  jarvisOpen: boolean;
}

export function TopBar({ onToggleJarvis, jarvisOpen }: TopBarProps) {
  const { theme, setTheme } = useTheme();

  return (
    <header className="flex h-14 items-center justify-between border-b bg-card px-6">
      <div>
        {/* Breadcrumb or page title will go here per-page */}
      </div>

      <div className="flex items-center gap-2">
        <Button
          variant={jarvisOpen ? "default" : "ghost"}
          size="sm"
          onClick={onToggleJarvis}
          className="gap-2"
        >
          <Sparkles className="h-4 w-4" />
          <span className="hidden sm:inline">Jarvis</span>
        </Button>

        <Button
          variant="ghost"
          size="icon"
          className="h-8 w-8"
          onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
        >
          <Sun className="h-4 w-4 rotate-0 scale-100 transition-all dark:-rotate-90 dark:scale-0" />
          <Moon className="absolute h-4 w-4 rotate-90 scale-0 transition-all dark:rotate-0 dark:scale-100" />
          <span className="sr-only">Toggle theme</span>
        </Button>

        <UserMenu />
      </div>
    </header>
  );
}
