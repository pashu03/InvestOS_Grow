"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Command } from "cmdk";
import { Search } from "lucide-react";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { NAV } from "@/components/layout/nav-config";
import { useUI } from "@/stores/ui";
import { api } from "@/lib/api";
import type { Instrument } from "@/lib/types";

export function CommandPalette() {
  const router = useRouter();
  const { commandOpen, setCommandOpen } = useUI();
  const [q, setQ] = useState("");
  const [results, setResults] = useState<Instrument[]>([]);

  useEffect(() => {
    if (!commandOpen) {
      setQ("");
      setResults([]);
      return;
    }
    if (q.trim().length < 1) {
      setResults([]);
      return;
    }
    const t = setTimeout(() => {
      api<{ items: Instrument[] }>(`/market/search?q=${encodeURIComponent(q.trim())}`)
        .then((r) => setResults(r.items))
        .catch(() => setResults([]));
    }, 150);
    return () => clearTimeout(t);
  }, [q, commandOpen]);

  const go = (href: string) => {
    setCommandOpen(false);
    router.push(href);
  };

  return (
    <Dialog open={commandOpen} onOpenChange={setCommandOpen}>
      <DialogContent className="p-0 sm:max-w-xl gap-0 overflow-hidden [&>button]:hidden sm:top-[20%] sm:translate-y-0">
        <DialogTitle className="sr-only">Search</DialogTitle>
        <Command shouldFilter={false} className="flex flex-col">
          <div className="flex items-center gap-2 border-b px-3">
            <Search className="h-4 w-4 text-muted-foreground" />
            <Command.Input value={q} onValueChange={setQ} placeholder="Search stocks, funds, or jump to a page…" className="h-12 flex-1 bg-transparent text-sm outline-none placeholder:text-muted-foreground" autoFocus />
          </div>
          <Command.List className="max-h-[60dvh] overflow-y-auto p-2">
            <Command.Empty className="px-3 py-6 text-center text-sm text-muted-foreground">No results.</Command.Empty>
            {results.length > 0 && (
              <Command.Group heading="Instruments" className="[&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:py-1 [&_[cmdk-group-heading]]:text-[11px] [&_[cmdk-group-heading]]:font-semibold [&_[cmdk-group-heading]]:uppercase [&_[cmdk-group-heading]]:text-muted-foreground">
                {results.map((r) => (
                  <Command.Item key={r.id} value={`inst-${r.symbol}`} onSelect={() => go(`/stocks/${r.symbol}`)} className="flex cursor-pointer items-center gap-3 rounded-md px-2 py-2 text-sm data-[selected=true]:bg-accent">
                    <span className="w-28 shrink-0 font-mono text-xs font-semibold">{r.symbol}</span>
                    <span className="flex-1 truncate">{r.name}</span>
                    <span className="text-[11px] text-muted-foreground">{r.instrument_type === "MF" ? "Fund" : r.exchange}</span>
                  </Command.Item>
                ))}
              </Command.Group>
            )}
            <Command.Group heading="Pages" className="[&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:py-1 [&_[cmdk-group-heading]]:text-[11px] [&_[cmdk-group-heading]]:font-semibold [&_[cmdk-group-heading]]:uppercase [&_[cmdk-group-heading]]:text-muted-foreground">
              {NAV.filter((n) => !q || n.label.toLowerCase().includes(q.toLowerCase())).map((n) => (
                <Command.Item key={n.href} value={`page-${n.href}`} onSelect={() => go(n.href)} className="flex cursor-pointer items-center gap-3 rounded-md px-2 py-2 text-sm data-[selected=true]:bg-accent">
                  <n.icon className="h-4 w-4 text-muted-foreground" />
                  {n.label}
                </Command.Item>
              ))}
            </Command.Group>
          </Command.List>
        </Command>
      </DialogContent>
    </Dialog>
  );
}
