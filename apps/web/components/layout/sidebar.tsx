"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Handshake,
  FileText,
  Users,
  GraduationCap,
  Image,
  BarChart3,
  Settings,
} from "lucide-react";
import { cn } from "@/lib/utils";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";

const navItems = [
  {
    label: "Command Center",
    href: "/",
    icon: LayoutDashboard,
    enabled: true,
  },
  {
    label: "Deals",
    href: "/deals",
    icon: Handshake,
    enabled: true,
  },
  {
    label: "Contracts",
    href: "/contracts",
    icon: FileText,
    enabled: true,
  },
  {
    label: "Prospects",
    href: "/prospects",
    icon: Users,
    enabled: true,
  },
  {
    label: "Training",
    href: "/training",
    icon: GraduationCap,
    enabled: true,
  },
  {
    label: "Listings",
    href: "/listings",
    icon: Image,
    enabled: true,
  },
  {
    label: "Analytics",
    href: "/analytics",
    icon: BarChart3,
    enabled: false,
  },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <TooltipProvider delay={0}>
      <aside className="flex h-screen w-16 flex-col items-center border-r bg-card py-4">
        {/* Logo */}
        <Link
          href="/"
          className="mb-8 flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-sm font-bold text-primary-foreground"
        >
          R+
        </Link>

        {/* Nav items */}
        <nav className="flex flex-1 flex-col items-center gap-1">
          {navItems.map((item) => {
            const isActive =
              item.href === "/"
                ? pathname === "/"
                : pathname.startsWith(item.href);

            const Icon = item.icon;
            const linkClassName = cn(
              "flex h-10 w-10 items-center justify-center rounded-lg transition-colors",
              isActive
                ? "bg-primary/10 text-primary"
                : item.enabled
                  ? "text-muted-foreground hover:bg-accent hover:text-foreground"
                  : "cursor-not-allowed text-muted-foreground/40"
            );

            return (
              <Tooltip key={item.href}>
                <TooltipTrigger
                  render={
                    <Link
                      href={item.enabled ? item.href : "#"}
                      className={linkClassName}
                    >
                      <Icon className="h-5 w-5" />
                    </Link>
                  }
                />
                <TooltipContent side="right" sideOffset={8}>
                  {item.label}
                  {!item.enabled && (
                    <span className="ml-1 text-muted-foreground">
                      (Coming soon)
                    </span>
                  )}
                </TooltipContent>
              </Tooltip>
            );
          })}
        </nav>

        {/* Settings at bottom */}
        <Tooltip>
          <TooltipTrigger
            render={
              <Link
                href="/settings"
                className={cn(
                  "flex h-10 w-10 items-center justify-center rounded-lg transition-colors",
                  pathname.startsWith("/settings")
                    ? "bg-primary/10 text-primary"
                    : "text-muted-foreground hover:bg-accent hover:text-foreground"
                )}
              >
                <Settings className="h-5 w-5" />
              </Link>
            }
          />
          <TooltipContent side="right" sideOffset={8}>
            Settings
          </TooltipContent>
        </Tooltip>
      </aside>
    </TooltipProvider>
  );
}
