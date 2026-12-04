# ROI+ Phase 1: Foundation — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stand up the ROI+ project scaffold with auth, database schema, design system, and dashboard layout shell — everything needed before building features.

**Architecture:** Next.js 15 App Router with TypeScript, Supabase for auth + database + realtime, shadcn/ui components customized with CSS variable theming (light/dark mode, orange brand). Monolith-first: single app, feature folders per module.

**Tech Stack:** Next.js 15, React 19, TypeScript 5, Tailwind CSS 4, shadcn/ui, @supabase/ssr, @tanstack/react-query, Zod, Lucide icons, next-themes, Sonner (toasts)

**Reference codebase:** ROI Prospect at `C:/Users/Chato/Downloads/roi-prospect-nova-main` — reuse Supabase project credentials, follow shadcn/ui patterns already established there.

---

## File Structure (Phase 1)

```
roi-plus/
├── app/
│   ├── layout.tsx                 # Root layout: fonts, theme provider, query provider
│   ├── globals.css                # Tailwind directives + CSS variable tokens
│   ├── (auth)/
│   │   ├── layout.tsx             # Centered auth layout (no sidebar)
│   │   ├── login/page.tsx         # Login page
│   │   └── signup/page.tsx        # Signup page
│   ├── (dashboard)/
│   │   ├── layout.tsx             # Sidebar + top bar + Jarvis sidebar shell
│   │   ├── page.tsx               # Command Center placeholder
│   │   ├── deals/page.tsx         # Deals placeholder
│   │   └── settings/
│   │       └── page.tsx           # Settings placeholder
│   └── api/
│       └── health/route.ts        # Health check endpoint
├── components/
│   ├── ui/                        # shadcn/ui primitives (installed via CLI)
│   │   ├── button.tsx
│   │   ├── input.tsx
│   │   ├── label.tsx
│   │   ├── card.tsx
│   │   ├── badge.tsx
│   │   ├── separator.tsx
│   │   ├── skeleton.tsx
│   │   ├── avatar.tsx
│   │   ├── dropdown-menu.tsx
│   │   ├── sheet.tsx
│   │   ├── tooltip.tsx
│   │   ├── dialog.tsx
│   │   ├── scroll-area.tsx
│   │   └── sonner.tsx
│   ├── providers/
│   │   ├── theme-provider.tsx     # next-themes wrapper
│   │   ├── query-provider.tsx     # TanStack React Query provider
│   │   └── auth-provider.tsx      # Supabase auth context
│   ├── layout/
│   │   ├── sidebar.tsx            # Main navigation sidebar
│   │   ├── top-bar.tsx            # Top bar with search, theme toggle, user menu
│   │   ├── jarvis-sidebar.tsx     # Right-side Jarvis panel (shell only)
│   │   └── user-menu.tsx          # User dropdown (profile, settings, logout)
│   └── auth/
│       ├── login-form.tsx         # Login form component
│       └── signup-form.tsx        # Signup form component
├── lib/
│   ├── supabase/
│   │   ├── client.ts              # Browser Supabase client
│   │   ├── server.ts              # Server-side Supabase client
│   │   ├── middleware.ts          # Auth middleware helper
│   │   └── types.ts               # Database types (generated + manual)
│   └── utils.ts                   # cn() utility
├── hooks/
│   └── use-user.ts                # Hook to get current user + organization
├── types/
│   └── database.ts                # Supabase Database type definition
├── supabase/
│   └── migrations/
│       └── 00001_foundation.sql   # Core schema: users, organizations, contacts, deals, etc.
├── middleware.ts                   # Next.js middleware for auth redirect
├── next.config.ts
├── tailwind.config.ts
├── tsconfig.json
├── postcss.config.mjs
├── components.json                # shadcn/ui config
├── package.json
├── .env.local.example
└── .gitignore
```

---

### Task 1: Project Scaffold

**Files:**
- Create: `roi-plus/package.json`
- Create: `roi-plus/next.config.ts`
- Create: `roi-plus/tsconfig.json`
- Create: `roi-plus/postcss.config.mjs`
- Create: `roi-plus/.gitignore`
- Create: `roi-plus/.env.local.example`

- [ ] **Step 1: Create Next.js project**

Run from `C:/Users/Chato/ROI+/.claude/worktrees/cool-jones`:

```bash
npx create-next-app@latest roi-plus --typescript --tailwind --eslint --app --src-dir=false --import-alias="@/*" --use-npm
```

When prompted:
- Would you like to use Turbopack? → Yes

- [ ] **Step 2: Verify project runs**

```bash
cd roi-plus && npm run dev
```

Expected: Dev server starts on http://localhost:3000 with the default Next.js page.

Kill the dev server (Ctrl+C).

- [ ] **Step 3: Install core dependencies**

```bash
npm install @supabase/supabase-js @supabase/ssr @tanstack/react-query zod lucide-react next-themes sonner class-variance-authority clsx tailwind-merge
```

- [ ] **Step 4: Install dev dependencies**

```bash
npm install -D @types/node supabase
```

- [ ] **Step 5: Create .env.local.example**

Create `roi-plus/.env.local.example`:

```env
# Supabase — reuse ROI Prospect credentials for testing
NEXT_PUBLIC_SUPABASE_URL=https://ttsmyxqzvgipxbqqotvt.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=your-anon-key-here

# Supabase service role (server-side only, never expose to client)
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key-here

# Claude API
ANTHROPIC_API_KEY=your-anthropic-key-here

# App
NEXT_PUBLIC_APP_URL=http://localhost:3000
```

- [ ] **Step 6: Create .env.local with actual credentials**

Copy `.env.local.example` to `.env.local` and fill in actual values from the existing ROI Prospect Supabase project. Check `C:/Users/Chato/Downloads/roi-prospect-nova-main/.env` for the Supabase URL and anon key.

```bash
cp .env.local.example .env.local
```

Then edit `.env.local` with the real credentials.

- [ ] **Step 7: Update .gitignore**

Append to `roi-plus/.gitignore`:

```
# Environment
.env.local
.env.*.local

# Supabase
supabase/.temp/

# Superpowers
.superpowers/
```

- [ ] **Step 8: Commit**

```bash
git add roi-plus/
git commit -m "feat: scaffold Next.js 15 project with core dependencies"
```

---

### Task 2: Tailwind + CSS Variable Theme System

**Files:**
- Modify: `roi-plus/app/globals.css`
- Modify: `roi-plus/tailwind.config.ts`
- Create: `roi-plus/lib/utils.ts`

- [ ] **Step 1: Create the cn() utility**

Create `roi-plus/lib/utils.ts`:

```typescript
import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
```

- [ ] **Step 2: Write globals.css with CSS variable tokens**

Replace the contents of `roi-plus/app/globals.css` with:

```css
@import "tailwindcss";

@custom-variant dark (&:is(.dark *));

@theme inline {
  --color-background: var(--background);
  --color-foreground: var(--foreground);
  --color-card: var(--card);
  --color-card-foreground: var(--card-foreground);
  --color-popover: var(--popover);
  --color-popover-foreground: var(--popover-foreground);
  --color-primary: var(--primary);
  --color-primary-foreground: var(--primary-foreground);
  --color-secondary: var(--secondary);
  --color-secondary-foreground: var(--secondary-foreground);
  --color-muted: var(--muted);
  --color-muted-foreground: var(--muted-foreground);
  --color-accent: var(--accent);
  --color-accent-foreground: var(--accent-foreground);
  --color-destructive: var(--destructive);
  --color-destructive-foreground: var(--destructive-foreground);
  --color-success: var(--success);
  --color-success-foreground: var(--success-foreground);
  --color-warning: var(--warning);
  --color-warning-foreground: var(--warning-foreground);
  --color-border: var(--border);
  --color-input: var(--input);
  --color-ring: var(--ring);
  --color-sidebar: var(--sidebar);
  --color-sidebar-foreground: var(--sidebar-foreground);
  --color-sidebar-border: var(--sidebar-border);
  --color-sidebar-accent: var(--sidebar-accent);
  --color-sidebar-accent-foreground: var(--sidebar-accent-foreground);
  --radius-sm: calc(var(--radius) - 4px);
  --radius-md: calc(var(--radius) - 2px);
  --radius-lg: var(--radius);
  --radius-xl: calc(var(--radius) + 4px);
}

:root {
  --radius: 0.625rem;

  /* Light mode — Stripe/Vercel inspired with ROI+ orange */
  --background: oklch(0.98 0.002 250);       /* #f5f5f7 */
  --foreground: oklch(0.15 0.01 250);        /* #1a1a1a */
  --card: oklch(1 0 0);                       /* #ffffff */
  --card-foreground: oklch(0.15 0.01 250);   /* #1a1a1a */
  --popover: oklch(1 0 0);                    /* #ffffff */
  --popover-foreground: oklch(0.15 0.01 250);
  --primary: oklch(0.65 0.19 45);            /* #FF6B00 — ROI+ orange */
  --primary-foreground: oklch(1 0 0);        /* white */
  --secondary: oklch(0.96 0.002 250);        /* #f0f0f2 */
  --secondary-foreground: oklch(0.25 0.01 250);
  --muted: oklch(0.96 0.002 250);
  --muted-foreground: oklch(0.55 0.01 250);  /* #999 */
  --accent: oklch(0.96 0.002 250);
  --accent-foreground: oklch(0.25 0.01 250);
  --destructive: oklch(0.58 0.22 25);        /* #ef4444 */
  --destructive-foreground: oklch(1 0 0);
  --success: oklch(0.65 0.2 145);            /* #22c55e */
  --success-foreground: oklch(1 0 0);
  --warning: oklch(0.75 0.18 75);            /* #f59e0b */
  --warning-foreground: oklch(0.15 0.01 250);
  --border: oklch(0.91 0.002 250);           /* #e5e5e7 */
  --input: oklch(0.91 0.002 250);
  --ring: oklch(0.65 0.19 45);              /* orange ring */
  --sidebar: oklch(1 0 0);
  --sidebar-foreground: oklch(0.15 0.01 250);
  --sidebar-border: oklch(0.91 0.002 250);
  --sidebar-accent: oklch(0.96 0.002 250);
  --sidebar-accent-foreground: oklch(0.15 0.01 250);
}

.dark {
  --background: oklch(0.16 0.005 270);       /* #1a1a1e */
  --foreground: oklch(0.95 0.002 250);       /* #f0f0f0 */
  --card: oklch(0.2 0.005 270);              /* #222226 */
  --card-foreground: oklch(0.95 0.002 250);
  --popover: oklch(0.2 0.005 270);
  --popover-foreground: oklch(0.95 0.002 250);
  --primary: oklch(0.65 0.19 45);            /* #FF6B00 — same in both modes */
  --primary-foreground: oklch(1 0 0);
  --secondary: oklch(0.22 0.005 270);
  --secondary-foreground: oklch(0.9 0.002 250);
  --muted: oklch(0.22 0.005 270);
  --muted-foreground: oklch(0.55 0.005 270); /* #777 */
  --accent: oklch(0.22 0.005 270);
  --accent-foreground: oklch(0.9 0.002 250);
  --destructive: oklch(0.65 0.2 25);         /* #f87171 */
  --destructive-foreground: oklch(1 0 0);
  --success: oklch(0.72 0.19 150);           /* #4ade80 */
  --success-foreground: oklch(0.15 0.01 250);
  --warning: oklch(0.8 0.16 80);             /* #fbbf24 */
  --warning-foreground: oklch(0.15 0.01 250);
  --border: oklch(0.27 0.005 270);           /* #2e2e33 */
  --input: oklch(0.27 0.005 270);
  --ring: oklch(0.65 0.19 45);
  --sidebar: oklch(0.2 0.005 270);
  --sidebar-foreground: oklch(0.95 0.002 250);
  --sidebar-border: oklch(0.27 0.005 270);
  --sidebar-accent: oklch(0.25 0.005 270);
  --sidebar-accent-foreground: oklch(0.95 0.002 250);
}

@layer base {
  * {
    @apply border-border;
  }
  body {
    @apply bg-background text-foreground;
    font-feature-settings: "rlig" 1, "calt" 1;
  }
}
```

- [ ] **Step 3: Update tailwind.config.ts**

Replace `roi-plus/tailwind.config.ts` with:

```typescript
import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./lib/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "var(--font-inter)", "system-ui", "sans-serif"],
      },
      keyframes: {
        "fade-in": {
          "0%": { opacity: "0", transform: "translateY(4px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
      },
      animation: {
        "fade-in": "fade-in 0.3s ease-out",
      },
    },
  },
  plugins: [require("tailwindcss-animate")],
};

export default config;
```

- [ ] **Step 4: Verify the build**

```bash
npm run build
```

Expected: Build succeeds with no errors.

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "feat: configure Tailwind CSS variable theme system with light/dark mode"
```

---

### Task 3: shadcn/ui Setup + Core Components

**Files:**
- Create: `roi-plus/components.json`
- Create: `roi-plus/components/ui/*.tsx` (via shadcn CLI)

- [ ] **Step 1: Initialize shadcn/ui**

```bash
npx shadcn@latest init
```

When prompted:
- Style: Default
- Base color: Slate
- CSS variables: Yes

This creates `components.json`. Verify it exists and has `"aliases"` pointing to `@/components`, `@/lib/utils`, etc.

- [ ] **Step 2: Install core UI components**

```bash
npx shadcn@latest add button input label card badge separator skeleton avatar dropdown-menu sheet tooltip dialog scroll-area sonner
```

This creates files in `roi-plus/components/ui/`.

- [ ] **Step 3: Verify components installed**

```bash
ls components/ui/
```

Expected: All 14 component files listed.

- [ ] **Step 4: Commit**

```bash
git add -A
git commit -m "feat: install shadcn/ui with 14 core components"
```

---

### Task 4: Providers — Theme, Query, Auth

**Files:**
- Create: `roi-plus/components/providers/theme-provider.tsx`
- Create: `roi-plus/components/providers/query-provider.tsx`
- Create: `roi-plus/components/providers/auth-provider.tsx`
- Create: `roi-plus/lib/supabase/client.ts`
- Create: `roi-plus/lib/supabase/server.ts`
- Create: `roi-plus/hooks/use-user.ts`

- [ ] **Step 1: Create the theme provider**

Create `roi-plus/components/providers/theme-provider.tsx`:

```typescript
"use client";

import * as React from "react";
import { ThemeProvider as NextThemesProvider } from "next-themes";

export function ThemeProvider({
  children,
  ...props
}: React.ComponentProps<typeof NextThemesProvider>) {
  return <NextThemesProvider {...props}>{children}</NextThemesProvider>;
}
```

- [ ] **Step 2: Create the React Query provider**

Create `roi-plus/components/providers/query-provider.tsx`:

```typescript
"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState } from "react";

export function QueryProvider({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 60 * 1000,
            retry: 1,
          },
        },
      })
  );

  return (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
}
```

- [ ] **Step 3: Create the Supabase browser client**

Create `roi-plus/lib/supabase/client.ts`:

```typescript
import { createBrowserClient } from "@supabase/ssr";
import type { Database } from "@/types/database";

export function createClient() {
  return createBrowserClient<Database>(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!
  );
}
```

- [ ] **Step 4: Create the Supabase server client**

Create `roi-plus/lib/supabase/server.ts`:

```typescript
import { createServerClient } from "@supabase/ssr";
import { cookies } from "next/headers";
import type { Database } from "@/types/database";

export async function createServerSupabaseClient() {
  const cookieStore = await cookies();

  return createServerClient<Database>(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!,
    {
      cookies: {
        getAll() {
          return cookieStore.getAll();
        },
        setAll(cookiesToSet) {
          try {
            cookiesToSet.forEach(({ name, value, options }) =>
              cookieStore.set(name, value, options)
            );
          } catch {
            // Ignore - called from a Server Component where cookies can't be set
          }
        },
      },
    }
  );
}
```

- [ ] **Step 5: Create the Database type placeholder**

Create `roi-plus/types/database.ts`:

```typescript
export type Json =
  | string
  | number
  | boolean
  | null
  | { [key: string]: Json | undefined }
  | Json[];

export interface Database {
  public: {
    Tables: {
      users: {
        Row: {
          id: string;
          email: string;
          full_name: string | null;
          phone: string | null;
          avatar_url: string | null;
          organization_id: string | null;
          role: "agent" | "team_lead" | "admin";
          timezone: string;
          preferences: Json | null;
          subscription_tier: "pro" | "team" | "elite";
          jarvis_style: Json | null;
          created_at: string;
          updated_at: string;
        };
        Insert: {
          id?: string;
          email: string;
          full_name?: string | null;
          phone?: string | null;
          avatar_url?: string | null;
          organization_id?: string | null;
          role?: "agent" | "team_lead" | "admin";
          timezone?: string;
          preferences?: Json | null;
          subscription_tier?: "pro" | "team" | "elite";
          jarvis_style?: Json | null;
          created_at?: string;
          updated_at?: string;
        };
        Update: {
          id?: string;
          email?: string;
          full_name?: string | null;
          phone?: string | null;
          avatar_url?: string | null;
          organization_id?: string | null;
          role?: "agent" | "team_lead" | "admin";
          timezone?: string;
          preferences?: Json | null;
          subscription_tier?: "pro" | "team" | "elite";
          jarvis_style?: Json | null;
          updated_at?: string;
        };
      };
      organizations: {
        Row: {
          id: string;
          name: string;
          branding: Json | null;
          owner_id: string;
          plan: string;
          seat_count: number;
          created_at: string;
          updated_at: string;
        };
        Insert: {
          id?: string;
          name: string;
          branding?: Json | null;
          owner_id: string;
          plan?: string;
          seat_count?: number;
          created_at?: string;
          updated_at?: string;
        };
        Update: {
          name?: string;
          branding?: Json | null;
          owner_id?: string;
          plan?: string;
          seat_count?: number;
          updated_at?: string;
        };
      };
    };
    Views: {};
    Functions: {};
    Enums: {};
  };
}
```

- [ ] **Step 6: Create the auth provider**

Create `roi-plus/components/providers/auth-provider.tsx`:

```typescript
"use client";

import {
  createContext,
  useContext,
  useEffect,
  useState,
  useCallback,
} from "react";
import type { User, Session } from "@supabase/supabase-js";
import { createClient } from "@/lib/supabase/client";

interface AuthContextType {
  user: User | null;
  session: Session | null;
  loading: boolean;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType>({
  user: null,
  session: null,
  loading: true,
  signOut: async () => {},
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [loading, setLoading] = useState(true);
  const supabase = createClient();

  useEffect(() => {
    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, session) => {
      setSession(session);
      setUser(session?.user ?? null);
      setLoading(false);
    });

    return () => subscription.unsubscribe();
  }, [supabase.auth]);

  const signOut = useCallback(async () => {
    await supabase.auth.signOut();
  }, [supabase.auth]);

  return (
    <AuthContext.Provider value={{ user, session, loading, signOut }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
```

- [ ] **Step 7: Create the use-user hook**

Create `roi-plus/hooks/use-user.ts`:

```typescript
"use client";

import { useQuery } from "@tanstack/react-query";
import { createClient } from "@/lib/supabase/client";
import { useAuth } from "@/components/providers/auth-provider";

export function useUser() {
  const { user: authUser } = useAuth();
  const supabase = createClient();

  return useQuery({
    queryKey: ["user-profile", authUser?.id],
    queryFn: async () => {
      if (!authUser) return null;

      const { data, error } = await supabase
        .from("users")
        .select("*, organizations(*)")
        .eq("id", authUser.id)
        .single();

      if (error) throw error;
      return data;
    },
    enabled: !!authUser,
  });
}
```

- [ ] **Step 8: Commit**

```bash
git add -A
git commit -m "feat: add theme, query, and auth providers with Supabase client"
```

---

### Task 5: Root Layout + Font Setup

**Files:**
- Modify: `roi-plus/app/layout.tsx`

- [ ] **Step 1: Update the root layout**

Replace `roi-plus/app/layout.tsx` with:

```typescript
import type { Metadata } from "next";
import { Inter } from "next/font/google";
import { ThemeProvider } from "@/components/providers/theme-provider";
import { QueryProvider } from "@/components/providers/query-provider";
import { AuthProvider } from "@/components/providers/auth-provider";
import { Toaster } from "@/components/ui/sonner";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
});

export const metadata: Metadata = {
  title: "ROI+",
  description: "The real estate operating system",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className={`${inter.variable} font-sans antialiased`}>
        <ThemeProvider
          attribute="class"
          defaultTheme="light"
          enableSystem
          disableTransitionOnChange
        >
          <QueryProvider>
            <AuthProvider>
              {children}
              <Toaster richColors position="bottom-right" />
            </AuthProvider>
          </QueryProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
```

- [ ] **Step 2: Verify the build**

```bash
npm run build
```

Expected: Build succeeds.

- [ ] **Step 3: Commit**

```bash
git add -A
git commit -m "feat: configure root layout with Inter font and provider stack"
```

---

### Task 6: Auth Middleware

**Files:**
- Create: `roi-plus/middleware.ts`
- Create: `roi-plus/lib/supabase/middleware.ts`

- [ ] **Step 1: Create the Supabase middleware helper**

Create `roi-plus/lib/supabase/middleware.ts`:

```typescript
import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";

export async function updateSession(request: NextRequest) {
  let supabaseResponse = NextResponse.next({ request });

  const supabase = createServerClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!,
    {
      cookies: {
        getAll() {
          return request.cookies.getAll();
        },
        setAll(cookiesToSet) {
          cookiesToSet.forEach(({ name, value, options }) =>
            request.cookies.set(name, value)
          );
          supabaseResponse = NextResponse.next({ request });
          cookiesToSet.forEach(({ name, value, options }) =>
            supabaseResponse.cookies.set(name, value, options)
          );
        },
      },
    }
  );

  const {
    data: { user },
  } = await supabase.auth.getUser();

  // Public routes that don't require auth
  const publicPaths = ["/login", "/signup", "/portal"];
  const isPublicPath = publicPaths.some((path) =>
    request.nextUrl.pathname.startsWith(path)
  );

  if (!user && !isPublicPath) {
    const url = request.nextUrl.clone();
    url.pathname = "/login";
    return NextResponse.redirect(url);
  }

  if (user && (request.nextUrl.pathname === "/login" || request.nextUrl.pathname === "/signup")) {
    const url = request.nextUrl.clone();
    url.pathname = "/";
    return NextResponse.redirect(url);
  }

  return supabaseResponse;
}
```

- [ ] **Step 2: Create the Next.js middleware entry**

Create `roi-plus/middleware.ts`:

```typescript
import { type NextRequest } from "next/server";
import { updateSession } from "@/lib/supabase/middleware";

export async function middleware(request: NextRequest) {
  return await updateSession(request);
}

export const config = {
  matcher: [
    /*
     * Match all request paths except:
     * - _next/static (static files)
     * - _next/image (image optimization)
     * - favicon.ico (favicon)
     * - public files (images, etc.)
     * - api routes (handled separately)
     */
    "/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp)$|api).*)",
  ],
};
```

- [ ] **Step 3: Commit**

```bash
git add -A
git commit -m "feat: add auth middleware for route protection"
```

---

### Task 7: Auth Pages — Login + Signup

**Files:**
- Create: `roi-plus/app/(auth)/layout.tsx`
- Create: `roi-plus/app/(auth)/login/page.tsx`
- Create: `roi-plus/app/(auth)/signup/page.tsx`
- Create: `roi-plus/components/auth/login-form.tsx`
- Create: `roi-plus/components/auth/signup-form.tsx`

- [ ] **Step 1: Create the auth layout**

Create `roi-plus/app/(auth)/layout.tsx`:

```typescript
export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-background px-4">
      <div className="w-full max-w-sm">{children}</div>
    </div>
  );
}
```

- [ ] **Step 2: Create the login form component**

Create `roi-plus/components/auth/login-form.tsx`:

```typescript
"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { createClient } from "@/lib/supabase/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { toast } from "sonner";

export function LoginForm() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const router = useRouter();
  const supabase = createClient();

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);

    const { error } = await supabase.auth.signInWithPassword({
      email,
      password,
    });

    if (error) {
      toast.error(error.message);
      setLoading(false);
      return;
    }

    router.push("/");
    router.refresh();
  }

  async function handleGoogleSignIn() {
    const { error } = await supabase.auth.signInWithOAuth({
      provider: "google",
      options: {
        redirectTo: `${window.location.origin}/api/auth/callback`,
      },
    });

    if (error) {
      toast.error(error.message);
    }
  }

  return (
    <div className="space-y-6">
      <div className="space-y-2 text-center">
        <div className="mx-auto mb-4 flex h-10 w-10 items-center justify-center rounded-lg bg-primary font-bold text-primary-foreground text-sm">
          R+
        </div>
        <h1 className="text-2xl font-semibold tracking-tight">Welcome back</h1>
        <p className="text-sm text-muted-foreground">
          Sign in to your ROI+ account
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="space-y-2">
          <Label htmlFor="email">Email</Label>
          <Input
            id="email"
            type="email"
            placeholder="you@example.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="password">Password</Label>
          <Input
            id="password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </div>
        <Button type="submit" className="w-full" disabled={loading}>
          {loading ? "Signing in..." : "Sign in"}
        </Button>
      </form>

      <div className="relative">
        <div className="absolute inset-0 flex items-center">
          <div className="w-full border-t" />
        </div>
        <div className="relative flex justify-center text-xs uppercase">
          <span className="bg-background px-2 text-muted-foreground">or</span>
        </div>
      </div>

      <Button
        variant="outline"
        className="w-full"
        onClick={handleGoogleSignIn}
      >
        Continue with Google
      </Button>

      <p className="text-center text-sm text-muted-foreground">
        Don&apos;t have an account?{" "}
        <Link href="/signup" className="text-primary hover:underline">
          Sign up
        </Link>
      </p>
    </div>
  );
}
```

- [ ] **Step 3: Create the login page**

Create `roi-plus/app/(auth)/login/page.tsx`:

```typescript
import { LoginForm } from "@/components/auth/login-form";

export default function LoginPage() {
  return <LoginForm />;
}
```

- [ ] **Step 4: Create the signup form component**

Create `roi-plus/components/auth/signup-form.tsx`:

```typescript
"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { createClient } from "@/lib/supabase/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { toast } from "sonner";

export function SignupForm() {
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const router = useRouter();
  const supabase = createClient();

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);

    const { error } = await supabase.auth.signUp({
      email,
      password,
      options: {
        data: {
          full_name: fullName,
        },
      },
    });

    if (error) {
      toast.error(error.message);
      setLoading(false);
      return;
    }

    toast.success("Check your email for a confirmation link.");
    router.push("/login");
  }

  return (
    <div className="space-y-6">
      <div className="space-y-2 text-center">
        <div className="mx-auto mb-4 flex h-10 w-10 items-center justify-center rounded-lg bg-primary font-bold text-primary-foreground text-sm">
          R+
        </div>
        <h1 className="text-2xl font-semibold tracking-tight">
          Create your account
        </h1>
        <p className="text-sm text-muted-foreground">
          Start running your business from one place
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="space-y-2">
          <Label htmlFor="name">Full name</Label>
          <Input
            id="name"
            type="text"
            placeholder="Isaiah Martinez"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            required
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="email">Email</Label>
          <Input
            id="email"
            type="email"
            placeholder="you@example.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="password">Password</Label>
          <Input
            id="password"
            type="password"
            placeholder="At least 8 characters"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            minLength={8}
          />
        </div>
        <Button type="submit" className="w-full" disabled={loading}>
          {loading ? "Creating account..." : "Create account"}
        </Button>
      </form>

      <p className="text-center text-sm text-muted-foreground">
        Already have an account?{" "}
        <Link href="/login" className="text-primary hover:underline">
          Sign in
        </Link>
      </p>
    </div>
  );
}
```

- [ ] **Step 5: Create the signup page**

Create `roi-plus/app/(auth)/signup/page.tsx`:

```typescript
import { SignupForm } from "@/components/auth/signup-form";

export default function SignupPage() {
  return <SignupForm />;
}
```

- [ ] **Step 6: Create the OAuth callback route**

Create `roi-plus/app/api/auth/callback/route.ts`:

```typescript
import { NextResponse } from "next/server";
import { createServerSupabaseClient } from "@/lib/supabase/server";

export async function GET(request: Request) {
  const { searchParams, origin } = new URL(request.url);
  const code = searchParams.get("code");
  const next = searchParams.get("next") ?? "/";

  if (code) {
    const supabase = await createServerSupabaseClient();
    const { error } = await supabase.auth.exchangeCodeForSession(code);

    if (!error) {
      return NextResponse.redirect(`${origin}${next}`);
    }
  }

  return NextResponse.redirect(`${origin}/login?error=auth_failed`);
}
```

- [ ] **Step 7: Commit**

```bash
git add -A
git commit -m "feat: add login and signup pages with email + Google OAuth"
```

---

### Task 8: Dashboard Layout Shell

**Files:**
- Create: `roi-plus/app/(dashboard)/layout.tsx`
- Create: `roi-plus/components/layout/sidebar.tsx`
- Create: `roi-plus/components/layout/top-bar.tsx`
- Create: `roi-plus/components/layout/jarvis-sidebar.tsx`
- Create: `roi-plus/components/layout/user-menu.tsx`

- [ ] **Step 1: Create the sidebar component**

Create `roi-plus/components/layout/sidebar.tsx`:

```typescript
"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Handshake,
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
    label: "Prospects",
    href: "/prospects",
    icon: Users,
    enabled: false,
  },
  {
    label: "Training",
    href: "/training",
    icon: GraduationCap,
    enabled: false,
  },
  {
    label: "Listings",
    href: "/listings",
    icon: Image,
    enabled: false,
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
    <TooltipProvider delayDuration={0}>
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

            return (
              <Tooltip key={item.href}>
                <TooltipTrigger asChild>
                  <Link
                    href={item.enabled ? item.href : "#"}
                    className={cn(
                      "flex h-10 w-10 items-center justify-center rounded-lg transition-colors",
                      isActive
                        ? "bg-primary/10 text-primary"
                        : item.enabled
                          ? "text-muted-foreground hover:bg-accent hover:text-foreground"
                          : "cursor-not-allowed text-muted-foreground/40"
                    )}
                  >
                    <item.icon className="h-5 w-5" />
                  </Link>
                </TooltipTrigger>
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
          <TooltipTrigger asChild>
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
          </TooltipTrigger>
          <TooltipContent side="right" sideOffset={8}>
            Settings
          </TooltipContent>
        </Tooltip>
      </aside>
    </TooltipProvider>
  );
}
```

- [ ] **Step 2: Create the user menu component**

Create `roi-plus/components/layout/user-menu.tsx`:

```typescript
"use client";

import { useAuth } from "@/components/providers/auth-provider";
import { useRouter } from "next/navigation";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { LogOut, Settings, User } from "lucide-react";

export function UserMenu() {
  const { user, signOut } = useAuth();
  const router = useRouter();

  const initials = user?.user_metadata?.full_name
    ? user.user_metadata.full_name
        .split(" ")
        .map((n: string) => n[0])
        .join("")
        .toUpperCase()
        .slice(0, 2)
    : user?.email?.[0]?.toUpperCase() ?? "?";

  async function handleSignOut() {
    await signOut();
    router.push("/login");
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button className="flex h-8 w-8 items-center justify-center rounded-full bg-muted text-xs font-medium transition-colors hover:bg-accent">
          <Avatar className="h-8 w-8">
            <AvatarFallback className="text-xs">{initials}</AvatarFallback>
          </Avatar>
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-48">
        <div className="px-2 py-1.5">
          <p className="text-sm font-medium">
            {user?.user_metadata?.full_name ?? "Agent"}
          </p>
          <p className="text-xs text-muted-foreground">{user?.email}</p>
        </div>
        <DropdownMenuSeparator />
        <DropdownMenuItem onClick={() => router.push("/settings")}>
          <Settings className="mr-2 h-4 w-4" />
          Settings
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuItem onClick={handleSignOut}>
          <LogOut className="mr-2 h-4 w-4" />
          Sign out
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
```

- [ ] **Step 3: Create the top bar component**

Create `roi-plus/components/layout/top-bar.tsx`:

```typescript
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
```

- [ ] **Step 4: Create the Jarvis sidebar shell**

Create `roi-plus/components/layout/jarvis-sidebar.tsx`:

```typescript
"use client";

import { Sparkles, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";

interface JarvisSidebarProps {
  open: boolean;
  onClose: () => void;
}

export function JarvisSidebar({ open, onClose }: JarvisSidebarProps) {
  if (!open) return null;

  return (
    <aside className="flex h-screen w-80 flex-col border-l bg-card">
      {/* Header */}
      <div className="flex items-center justify-between border-b px-4 py-3">
        <div className="flex items-center gap-2">
          <div className="flex h-7 w-7 items-center justify-center rounded-full bg-primary">
            <Sparkles className="h-3.5 w-3.5 text-primary-foreground" />
          </div>
          <span className="text-sm font-semibold">Jarvis</span>
        </div>
        <Button variant="ghost" size="icon" className="h-7 w-7" onClick={onClose}>
          <X className="h-4 w-4" />
        </Button>
      </div>

      {/* Content — placeholder for Phase 3 */}
      <ScrollArea className="flex-1 p-4">
        <div className="space-y-4">
          <div className="rounded-lg border border-dashed p-4 text-center">
            <Sparkles className="mx-auto mb-2 h-8 w-8 text-muted-foreground/40" />
            <p className="text-sm text-muted-foreground">
              Jarvis intelligence coming soon.
            </p>
            <p className="mt-1 text-xs text-muted-foreground/60">
              Proactive insights, quick actions, and workflows will appear here.
            </p>
          </div>
        </div>
      </ScrollArea>

      {/* Input — placeholder for natural language commands */}
      <div className="border-t p-3">
        <div className="flex items-center gap-2 rounded-lg border bg-background px-3 py-2">
          <input
            type="text"
            placeholder="Ask Jarvis anything..."
            className="flex-1 bg-transparent text-sm outline-none placeholder:text-muted-foreground/50"
            disabled
          />
        </div>
      </div>
    </aside>
  );
}
```

- [ ] **Step 5: Create the dashboard layout**

Create `roi-plus/app/(dashboard)/layout.tsx`:

```typescript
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
```

- [ ] **Step 6: Commit**

```bash
git add -A
git commit -m "feat: add dashboard layout with sidebar, top bar, and Jarvis panel shell"
```

---

### Task 9: Placeholder Pages

**Files:**
- Create: `roi-plus/app/(dashboard)/page.tsx`
- Create: `roi-plus/app/(dashboard)/deals/page.tsx`
- Create: `roi-plus/app/(dashboard)/settings/page.tsx`
- Create: `roi-plus/app/api/health/route.ts`

- [ ] **Step 1: Create the Command Center placeholder**

Create `roi-plus/app/(dashboard)/page.tsx`:

```typescript
import { LayoutDashboard } from "lucide-react";

export default function CommandCenterPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          Command Center
        </h1>
        <p className="text-sm text-muted-foreground">
          Your entire business at a glance.
        </p>
      </div>

      <div className="flex min-h-[400px] items-center justify-center rounded-lg border border-dashed">
        <div className="text-center">
          <LayoutDashboard className="mx-auto mb-3 h-10 w-10 text-muted-foreground/30" />
          <p className="text-sm font-medium text-muted-foreground">
            Command Center — Phase 5
          </p>
          <p className="mt-1 text-xs text-muted-foreground/60">
            KPIs, Jarvis briefing, deals needing attention, and today&apos;s
            tasks.
          </p>
        </div>
      </div>
    </div>
  );
}
```

- [ ] **Step 2: Create the Deals placeholder**

Create `roi-plus/app/(dashboard)/deals/page.tsx`:

```typescript
import { Handshake } from "lucide-react";

export default function DealsPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Deals</h1>
        <p className="text-sm text-muted-foreground">
          Track every transaction from contract to close.
        </p>
      </div>

      <div className="flex min-h-[400px] items-center justify-center rounded-lg border border-dashed">
        <div className="text-center">
          <Handshake className="mx-auto mb-3 h-10 w-10 text-muted-foreground/30" />
          <p className="text-sm font-medium text-muted-foreground">
            Deal Management — Phase 2
          </p>
          <p className="mt-1 text-xs text-muted-foreground/60">
            Deal list, timeline, milestones, health scores, and contract
            parsing.
          </p>
        </div>
      </div>
    </div>
  );
}
```

- [ ] **Step 3: Create the Settings placeholder**

Create `roi-plus/app/(dashboard)/settings/page.tsx`:

```typescript
import { Settings } from "lucide-react";

export default function SettingsPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Settings</h1>
        <p className="text-sm text-muted-foreground">
          Manage your account, integrations, and preferences.
        </p>
      </div>

      <div className="flex min-h-[400px] items-center justify-center rounded-lg border border-dashed">
        <div className="text-center">
          <Settings className="mx-auto mb-3 h-10 w-10 text-muted-foreground/30" />
          <p className="text-sm font-medium text-muted-foreground">
            Settings & Integrations — Phase 6
          </p>
          <p className="mt-1 text-xs text-muted-foreground/60">
            Profile, CRM connections, email, calendar, and preferences.
          </p>
        </div>
      </div>
    </div>
  );
}
```

- [ ] **Step 4: Create the health check API route**

Create `roi-plus/app/api/health/route.ts`:

```typescript
import { NextResponse } from "next/server";

export async function GET() {
  return NextResponse.json({
    status: "ok",
    app: "roi-plus",
    timestamp: new Date().toISOString(),
  });
}
```

- [ ] **Step 5: Verify the dev server**

```bash
cd roi-plus && npm run dev
```

Visit http://localhost:3000 — should redirect to /login (no session).
Visit http://localhost:3000/api/health — should return JSON `{"status":"ok","app":"roi-plus",...}`.

- [ ] **Step 6: Commit**

```bash
git add -A
git commit -m "feat: add placeholder pages for Command Center, Deals, Settings, and health API"
```

---

### Task 10: Database Migration — Foundation Schema

**Files:**
- Create: `roi-plus/supabase/migrations/00001_foundation.sql`

- [ ] **Step 1: Write the foundation migration**

Create `roi-plus/supabase/migrations/00001_foundation.sql`:

```sql
-- ROI+ Foundation Schema
-- Core tables for users, organizations, contacts, deals, milestones,
-- stakeholders, activities, tasks, Jarvis insights, workflows, messages,
-- integrations, emails, and sync log.

-- ============================================================
-- EXTENSIONS
-- ============================================================
create extension if not exists "uuid-ossp";

-- ============================================================
-- ORGANIZATIONS
-- ============================================================
create table public.organizations (
  id uuid primary key default uuid_generate_v4(),
  name text not null,
  branding jsonb default '{}',
  owner_id uuid not null,
  plan text not null default 'pro',
  seat_count int not null default 1,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- ============================================================
-- USERS (extends Supabase auth.users)
-- ============================================================
create table public.users (
  id uuid primary key references auth.users(id) on delete cascade,
  email text not null,
  full_name text,
  phone text,
  avatar_url text,
  organization_id uuid references public.organizations(id),
  role text not null default 'agent' check (role in ('agent', 'team_lead', 'admin')),
  timezone text not null default 'America/Denver',
  preferences jsonb default '{}',
  subscription_tier text not null default 'pro' check (subscription_tier in ('pro', 'team', 'elite')),
  jarvis_style jsonb default '{}',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- Add FK from organizations.owner_id to users after users table exists
alter table public.organizations
  add constraint organizations_owner_id_fkey
  foreign key (owner_id) references public.users(id);

-- ============================================================
-- CONTACTS
-- ============================================================
create table public.contacts (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  first_name text not null,
  last_name text,
  email text,
  phone text,
  type text not null default 'lead' check (type in ('lead', 'client', 'past_client', 'sphere', 'vendor')),
  source text check (source in ('zillow', 'realtor', 'sphere', 'referral', 'fsbo', 'expired', 'manual', 'other')),
  lead_score int default 0 check (lead_score >= 0 and lead_score <= 100),
  stage text not null default 'new' check (stage in ('new', 'hot', 'warm', 'nurture', 'archive', 'client', 'past_client')),
  tags text[] default '{}',
  ai_summary text,
  last_contacted_at timestamptz,
  next_follow_up_at timestamptz,
  external_crm_id text,
  external_crm_source text,
  metadata jsonb default '{}',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index idx_contacts_org_stage on public.contacts(organization_id, stage);
create index idx_contacts_org_last_contacted on public.contacts(organization_id, last_contacted_at);
create index idx_contacts_lead_score on public.contacts(lead_score);

-- ============================================================
-- DEALS
-- ============================================================
create table public.deals (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  agent_id uuid not null references public.users(id),
  type text not null default 'buyer' check (type in ('buyer', 'seller', 'dual')),
  status text not null default 'active' check (status in ('active', 'pending', 'closed', 'fallen_through', 'archived')),
  property_address text not null,
  city text,
  state text,
  zip text,
  contract_price numeric(12, 2),
  earnest_money numeric(10, 2),
  option_fee numeric(10, 2),
  contract_date date,
  projected_close_date date,
  actual_close_date date,
  health_score int default 100 check (health_score >= 0 and health_score <= 100),
  client_contact_id uuid references public.contacts(id),
  client_portal_slug text unique,
  parsed_contract_data jsonb default '{}',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index idx_deals_org_status on public.deals(organization_id, status);
create index idx_deals_health on public.deals(health_score);
create index idx_deals_close_date on public.deals(projected_close_date);
create index idx_deals_portal_slug on public.deals(client_portal_slug);

-- ============================================================
-- DEAL MILESTONES
-- ============================================================
create table public.deal_milestones (
  id uuid primary key default uuid_generate_v4(),
  deal_id uuid not null references public.deals(id) on delete cascade,
  name text not null,
  label text not null,
  milestone_date date,
  completed_at timestamptz,
  status text not null default 'upcoming' check (status in ('upcoming', 'complete', 'overdue', 'at_risk')),
  calendar_synced boolean not null default false,
  calendar_event_id text,
  reminder_config jsonb default '{"3_days": true, "1_day": true, "morning_of": true}',
  notes text,
  is_custom boolean not null default false,
  sort_order int not null default 0,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index idx_milestones_deal on public.deal_milestones(deal_id, milestone_date, status);

-- ============================================================
-- DEAL STAKEHOLDERS
-- ============================================================
create table public.deal_stakeholders (
  id uuid primary key default uuid_generate_v4(),
  deal_id uuid not null references public.deals(id) on delete cascade,
  role text not null check (role in ('buyer', 'seller', 'buyer_agent', 'seller_agent', 'lender', 'title', 'inspector', 'appraiser', 'attorney', 'other')),
  name text not null,
  email text,
  phone text,
  company text,
  last_activity_at timestamptz,
  created_at timestamptz not null default now()
);

-- ============================================================
-- ACTIVITIES
-- ============================================================
create table public.activities (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  entity_type text not null check (entity_type in ('deal', 'contact')),
  entity_id uuid not null,
  activity_type text not null check (activity_type in ('note', 'email', 'text', 'call', 'milestone_update', 'jarvis_alert', 'document_upload', 'status_change')),
  content text,
  author_type text not null default 'user' check (author_type in ('user', 'jarvis', 'system')),
  author_id uuid,
  created_at timestamptz not null default now()
);

create index idx_activities_entity on public.activities(entity_type, entity_id, created_at desc);

-- ============================================================
-- TASKS
-- ============================================================
create table public.tasks (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  user_id uuid not null references public.users(id),
  title text not null,
  description text,
  source text not null default 'manual' check (source in ('manual', 'jarvis', 'workflow')),
  related_entity_type text,
  related_entity_id uuid,
  status text not null default 'pending' check (status in ('pending', 'completed', 'dismissed')),
  due_date date,
  completed_at timestamptz,
  created_at timestamptz not null default now()
);

create index idx_tasks_user_status on public.tasks(organization_id, user_id, status, due_date);

-- ============================================================
-- JARVIS INSIGHTS
-- ============================================================
create table public.jarvis_insights (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  user_id uuid not null references public.users(id),
  entity_type text,
  entity_id uuid,
  urgency text not null default 'info' check (urgency in ('critical', 'warning', 'info')),
  summary text not null,
  detail text,
  suggested_action jsonb,
  status text not null default 'active' check (status in ('active', 'dismissed', 'acted_on')),
  expires_at timestamptz,
  created_at timestamptz not null default now()
);

create index idx_insights_user_status on public.jarvis_insights(organization_id, user_id, status, urgency);

-- ============================================================
-- WORKFLOWS
-- ============================================================
create table public.workflows (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  created_by uuid not null references public.users(id),
  name text not null,
  description text,
  trigger_type text not null default 'manual' check (trigger_type in ('manual', 'scheduled', 'event')),
  schedule text, -- cron expression
  query_definition jsonb not null default '{}',
  action_type text not null default 'text' check (action_type in ('text', 'email', 'task', 'multi')),
  message_template text,
  auto_approve boolean not null default false,
  is_active boolean not null default true,
  last_run_at timestamptz,
  next_run_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- ============================================================
-- WORKFLOW RUNS
-- ============================================================
create table public.workflow_runs (
  id uuid primary key default uuid_generate_v4(),
  workflow_id uuid not null references public.workflows(id) on delete cascade,
  status text not null default 'pending_approval' check (status in ('pending_approval', 'approved', 'executing', 'completed', 'cancelled')),
  matched_contacts int not null default 0,
  messages_sent int not null default 0,
  errors int not null default 0,
  preview_data jsonb default '{}',
  approved_by uuid references public.users(id),
  approved_at timestamptz,
  completed_at timestamptz,
  created_at timestamptz not null default now()
);

-- ============================================================
-- MESSAGE QUEUE
-- ============================================================
create table public.message_queue (
  id uuid primary key default uuid_generate_v4(),
  workflow_run_id uuid references public.workflow_runs(id) on delete set null,
  contact_id uuid not null references public.contacts(id),
  channel text not null check (channel in ('text', 'email')),
  content text not null,
  subject text, -- for email
  status text not null default 'queued' check (status in ('queued', 'sent', 'delivered', 'failed', 'bounced')),
  scheduled_for timestamptz,
  sent_at timestamptz,
  error_detail text,
  created_at timestamptz not null default now()
);

create index idx_message_queue_status on public.message_queue(status, scheduled_for);

-- ============================================================
-- INTEGRATIONS
-- ============================================================
create table public.integrations (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  user_id uuid not null references public.users(id),
  provider text not null,
  type text not null check (type in ('email', 'crm', 'calendar', 'sms', 'data')),
  credentials jsonb default '{}', -- encrypted via Supabase Vault in production
  status text not null default 'disconnected' check (status in ('connected', 'error', 'disconnected', 'syncing')),
  last_sync_at timestamptz,
  sync_health text default 'healthy' check (sync_health in ('healthy', 'degraded', 'failed')),
  config jsonb default '{}',
  error_detail text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- ============================================================
-- SYNC LOG
-- ============================================================
create table public.sync_log (
  id uuid primary key default uuid_generate_v4(),
  integration_id uuid not null references public.integrations(id) on delete cascade,
  direction text not null check (direction in ('inbound', 'outbound')),
  entity_type text not null,
  records_processed int not null default 0,
  records_created int not null default 0,
  records_updated int not null default 0,
  errors int not null default 0,
  started_at timestamptz not null default now(),
  completed_at timestamptz,
  error_details jsonb
);

-- ============================================================
-- EMAILS
-- ============================================================
create table public.emails (
  id uuid primary key default uuid_generate_v4(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  user_id uuid not null references public.users(id),
  contact_id uuid references public.contacts(id),
  deal_id uuid references public.deals(id),
  direction text not null check (direction in ('inbound', 'outbound')),
  from_address text not null,
  to_address text not null,
  subject text,
  body_preview text,
  body_html text,
  thread_id text,
  status text not null default 'received' check (status in ('received', 'draft', 'pending_approval', 'sent', 'failed')),
  source text not null default 'gmail' check (source in ('gmail', 'outlook', 'jarvis_draft')),
  opened_at timestamptz,
  created_at timestamptz not null default now()
);

create index idx_emails_org_contact on public.emails(organization_id, contact_id);
create index idx_emails_thread on public.emails(thread_id);

-- ============================================================
-- ROW LEVEL SECURITY
-- ============================================================

-- Enable RLS on all tables
alter table public.organizations enable row level security;
alter table public.users enable row level security;
alter table public.contacts enable row level security;
alter table public.deals enable row level security;
alter table public.deal_milestones enable row level security;
alter table public.deal_stakeholders enable row level security;
alter table public.activities enable row level security;
alter table public.tasks enable row level security;
alter table public.jarvis_insights enable row level security;
alter table public.workflows enable row level security;
alter table public.workflow_runs enable row level security;
alter table public.message_queue enable row level security;
alter table public.integrations enable row level security;
alter table public.sync_log enable row level security;
alter table public.emails enable row level security;

-- Users: can read/write own row
create policy "users_own_row" on public.users
  for all using (auth.uid() = id);

-- Organizations: members can read their org
create policy "org_members_read" on public.organizations
  for select using (
    id in (select organization_id from public.users where id = auth.uid())
  );

-- Organizations: owner can update
create policy "org_owner_update" on public.organizations
  for update using (owner_id = auth.uid());

-- Organization-scoped tables: match user's organization_id
-- Helper function to get current user's org
create or replace function public.user_org_id()
returns uuid
language sql
stable
security definer
as $$
  select organization_id from public.users where id = auth.uid()
$$;

-- Contacts
create policy "contacts_org_isolation" on public.contacts
  for all using (organization_id = public.user_org_id());

-- Deals
create policy "deals_org_isolation" on public.deals
  for all using (organization_id = public.user_org_id());

-- Deal milestones: via deal's organization
create policy "milestones_via_deal" on public.deal_milestones
  for all using (
    deal_id in (select id from public.deals where organization_id = public.user_org_id())
  );

-- Deal stakeholders: via deal's organization
create policy "stakeholders_via_deal" on public.deal_stakeholders
  for all using (
    deal_id in (select id from public.deals where organization_id = public.user_org_id())
  );

-- Activities
create policy "activities_org_isolation" on public.activities
  for all using (organization_id = public.user_org_id());

-- Tasks
create policy "tasks_org_isolation" on public.tasks
  for all using (organization_id = public.user_org_id());

-- Jarvis insights
create policy "insights_org_isolation" on public.jarvis_insights
  for all using (organization_id = public.user_org_id());

-- Workflows
create policy "workflows_org_isolation" on public.workflows
  for all using (organization_id = public.user_org_id());

-- Workflow runs: via workflow's organization
create policy "runs_via_workflow" on public.workflow_runs
  for all using (
    workflow_id in (select id from public.workflows where organization_id = public.user_org_id())
  );

-- Message queue: via contact's organization
create policy "messages_via_contact" on public.message_queue
  for all using (
    contact_id in (select id from public.contacts where organization_id = public.user_org_id())
  );

-- Integrations
create policy "integrations_org_isolation" on public.integrations
  for all using (organization_id = public.user_org_id());

-- Sync log: via integration's organization
create policy "sync_log_via_integration" on public.sync_log
  for all using (
    integration_id in (select id from public.integrations where organization_id = public.user_org_id())
  );

-- Emails
create policy "emails_org_isolation" on public.emails
  for all using (organization_id = public.user_org_id());

-- ============================================================
-- AUTO-CREATE USER PROFILE ON SIGNUP
-- ============================================================
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer set search_path = ''
as $$
declare
  new_org_id uuid;
begin
  -- Create a personal organization for the new user
  insert into public.organizations (name, owner_id, plan, seat_count)
  values (
    coalesce(new.raw_user_meta_data->>'full_name', new.email) || '''s Team',
    new.id,
    'pro',
    1
  )
  returning id into new_org_id;

  -- Create the user profile
  insert into public.users (id, email, full_name, organization_id)
  values (
    new.id,
    new.email,
    coalesce(new.raw_user_meta_data->>'full_name', null),
    new_org_id
  );

  return new;
end;
$$;

-- Trigger on auth.users insert
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- ============================================================
-- UPDATED_AT TRIGGER
-- ============================================================
create or replace function public.update_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

create trigger set_updated_at before update on public.organizations for each row execute function public.update_updated_at();
create trigger set_updated_at before update on public.users for each row execute function public.update_updated_at();
create trigger set_updated_at before update on public.contacts for each row execute function public.update_updated_at();
create trigger set_updated_at before update on public.deals for each row execute function public.update_updated_at();
create trigger set_updated_at before update on public.deal_milestones for each row execute function public.update_updated_at();
create trigger set_updated_at before update on public.workflows for each row execute function public.update_updated_at();
create trigger set_updated_at before update on public.integrations for each row execute function public.update_updated_at();
```

- [ ] **Step 2: Apply the migration to Supabase**

If using the shared ROI Prospect Supabase project for testing, run this SQL directly in the Supabase SQL editor (Dashboard → SQL Editor → paste the migration). Do NOT drop existing ROI Prospect tables — this migration creates new tables only.

Alternatively, if using a new Supabase project:

```bash
npx supabase db push
```

- [ ] **Step 3: Verify tables exist**

In the Supabase dashboard, check that all 15 tables were created:
organizations, users, contacts, deals, deal_milestones, deal_stakeholders, activities, tasks, jarvis_insights, workflows, workflow_runs, message_queue, integrations, sync_log, emails.

- [ ] **Step 4: Commit**

```bash
git add -A
git commit -m "feat: add foundation database schema with RLS and auto-provisioning trigger"
```

---

### Task 11: Verify End-to-End Auth Flow

**Files:** None (integration test)

- [ ] **Step 1: Start the dev server**

```bash
cd roi-plus && npm run dev
```

- [ ] **Step 2: Test the login redirect**

Visit http://localhost:3000 in the browser.
Expected: Redirected to /login. See the login form with email/password fields, Google OAuth button, and link to signup.

- [ ] **Step 3: Test the signup page**

Click "Sign up" link or visit http://localhost:3000/signup.
Expected: See the signup form with name, email, password fields.

- [ ] **Step 4: Create a test account**

Sign up with a test email. Check that:
1. Supabase auth.users gets a new row
2. The `handle_new_user` trigger creates a row in `public.users`
3. The trigger creates a row in `public.organizations`
4. After confirming the email (or if email confirmation is disabled in Supabase), signing in redirects to `/` showing the Command Center placeholder

- [ ] **Step 5: Test the dashboard layout**

After signing in, verify:
1. Left sidebar with R+ logo and nav icons visible
2. Top bar with Jarvis toggle, theme switcher, and user avatar
3. Clicking Jarvis button opens the right sidebar
4. Theme toggle switches between light and dark mode
5. User menu shows email and sign out option
6. Signing out redirects to /login

- [ ] **Step 6: Test the health endpoint**

Visit http://localhost:3000/api/health.
Expected: `{"status":"ok","app":"roi-plus","timestamp":"..."}`

- [ ] **Step 7: Commit any fixes**

If any bugs were found and fixed during testing:

```bash
git add -A
git commit -m "fix: address issues found during end-to-end auth testing"
```

---

### Task 12: Deploy to Vercel

**Files:**
- Modify: `roi-plus/next.config.ts` (if needed)

- [ ] **Step 1: Push to GitHub**

Create a new GitHub repo (or use the existing one). Push the roi-plus directory:

```bash
cd roi-plus
git remote add origin https://github.com/YOUR_USERNAME/roi-plus.git
git push -u origin main
```

Or if using the existing repo, just push the branch.

- [ ] **Step 2: Connect to Vercel**

Either use `vercel` CLI:

```bash
npx vercel
```

Or connect via the Vercel dashboard by importing the GitHub repo.

- [ ] **Step 3: Set environment variables in Vercel**

In the Vercel project settings, add:
- `NEXT_PUBLIC_SUPABASE_URL`
- `NEXT_PUBLIC_SUPABASE_ANON_KEY`
- `SUPABASE_SERVICE_ROLE_KEY`
- `ANTHROPIC_API_KEY`

- [ ] **Step 4: Verify deployment**

Visit the deployed URL. Confirm:
1. /login page loads
2. Sign in works
3. Dashboard layout renders
4. Light/dark mode works
5. /api/health returns JSON

- [ ] **Step 5: Commit any deployment fixes**

```bash
git add -A
git commit -m "chore: deployment configuration for Vercel"
```
