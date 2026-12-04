"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Bot, History, Plus, Send, ShieldCheck, Sparkles, Trash2, User as UserIcon } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/input";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { PageHeader } from "@/components/finance/widgets";
import { keys, useAIBrief, useAIStatus, useConversation, useConversations, useInvalidate } from "@/lib/queries";
import { api, ApiError } from "@/lib/api";
import type { AIMessage } from "@/lib/types";
import { cn, timeAgo } from "@/lib/utils";

function Message({ m }: { m: AIMessage }) {
  const isUser = m.role === "user";
  return (
    <div className={cn("flex gap-2.5", isUser && "flex-row-reverse")}>
      <div className={cn("flex h-7 w-7 shrink-0 items-center justify-center rounded-full", isUser ? "bg-secondary" : "bg-primary/15 text-primary")}>{isUser ? <UserIcon className="h-3.5 w-3.5" /> : <Bot className="h-3.5 w-3.5" />}</div>
      <div className={cn("max-w-[88%] sm:max-w-[78%] space-y-1.5", isUser && "text-right")}>
        <div className={cn("inline-block rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed text-left whitespace-pre-wrap", isUser ? "bg-primary text-primary-foreground rounded-tr-sm" : "bg-card border border-border rounded-tl-sm")}>{m.content}</div>
        {!isUser && (
          <div className="flex flex-wrap items-center gap-1 text-[10px] text-muted-foreground">
            {m.data?.kinds?.map((k) => <Badge key={k} variant={k === "fact" ? "info" : k === "estimate" ? "warning" : "muted"} className="capitalize text-[10px] px-1.5 py-0">{k}</Badge>)}
            {m.data?.sources?.length ? <span>· sources: {m.data.sources.join(", ")}</span> : null}
            {m.provider && <span>· {m.provider}{m.model ? `/${m.model}` : ""}</span>}
            {m.data?.fallback_reason && <span className="text-warning">· fell back to local engine</span>}
          </div>
        )}
      </div>
    </div>
  );
}

export default function AssistantPage() {
  const status = useAIStatus();
  const brief = useAIBrief();
  const convs = useConversations();
  const invalidate = useInvalidate();
  const [convId, setConvId] = useState<string | null>(null);
  const conv = useConversation(convId);
  const [pending, setPending] = useState<AIMessage[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [histOpen, setHistOpen] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const messages = [...(conv.data?.messages ?? []), ...pending];

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length, sending]);

  const ask = async (q: string) => {
    const question = q.trim();
    if (!question || sending) return;
    setInput("");
    setSending(true);
    setPending((p) => [...p, { id: `tmp-${Date.now()}`, role: "user", content: question, provider: null, model: null, data: {}, created_at: null }]);
    try {
      const r = await api<{ conversation_id: string; message: AIMessage }>("/ai/ask", { body: { question, conversation_id: convId } });
      setConvId(r.conversation_id);
      setPending([]);
      invalidate(keys.conversation(r.conversation_id), keys.conversations);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "The assistant is unavailable");
      setPending([]);
    } finally {
      setSending(false);
    }
  };

  const del = async (id: string) => {
    await api(`/ai/conversations/${id}`, { method: "DELETE" });
    if (id === convId) setConvId(null);
    invalidate(keys.conversations);
  };

  const providerLabel = status.data?.active_provider === "local" ? "Deterministic insight engine" : `${status.data?.active_provider} (external)`;

  return (
    <>
      <PageHeader title="AI Investment Assistant" description="Grounded in your portfolio numbers; never invents data." actions={<><Button variant="outline" size="sm" onClick={() => setHistOpen(true)}><History /> History</Button><Button size="sm" variant="outline" onClick={() => { setConvId(null); setPending([]); }}><Plus /> New chat</Button></>} />
      <div className="grid gap-4 xl:grid-cols-[1fr_320px]">
        <Card className="flex min-h-[60dvh] flex-col xl:min-h-[70dvh]">
          <CardHeader className="flex-row items-center justify-between gap-2 border-b border-border py-3">
            <div className="flex items-center gap-2 text-xs text-muted-foreground"><ShieldCheck className="h-4 w-4 text-gain" /> {status.isLoading ? "…" : providerLabel}{status.data && !status.data.consent && <Badge variant="muted">No external sharing</Badge>}</div>
            {status.data && !status.data.consent && <Link href="/settings?tab=ai" className="text-xs text-primary hover:underline">Enable Claude / OpenAI / Gemini</Link>}
          </CardHeader>
          <CardContent className="flex flex-1 flex-col gap-4 p-4 sm:p-5">
            <div className="flex-1 space-y-4 overflow-y-auto">
              {conv.isLoading && convId ? <Skeleton className="h-24" /> : messages.length === 0 ? (
                <div className="flex h-full flex-col items-center justify-center gap-4 py-8 text-center">
                  <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-primary/10 text-primary"><Sparkles className="h-6 w-6" /></div>
                  <div><p className="font-medium">Ask about your portfolio</p><p className="mt-1 max-w-md text-xs text-muted-foreground">Answers cite the exact figures they rely on and label facts, estimates and interpretation separately. The assistant can never place orders.</p></div>
                  <div className="grid w-full max-w-2xl gap-2 sm:grid-cols-2">
                    {status.data?.suggested_questions.map((q) => <button key={q} type="button" onClick={() => ask(q)} className="rounded-lg border border-border bg-card px-3 py-2.5 text-left text-xs hover:bg-accent">{q}</button>)}
                  </div>
                </div>
              ) : messages.map((m) => <Message key={m.id} m={m} />)}
              {sending && <div className="flex items-center gap-2 text-xs text-muted-foreground"><span className="flex gap-1"><span className="h-1.5 w-1.5 animate-bounce rounded-full bg-muted-foreground" /><span className="h-1.5 w-1.5 animate-bounce rounded-full bg-muted-foreground [animation-delay:120ms]" /><span className="h-1.5 w-1.5 animate-bounce rounded-full bg-muted-foreground [animation-delay:240ms]" /></span> Analysing your portfolio…</div>}
              <div ref={bottomRef} />
            </div>
            <form onSubmit={(e) => { e.preventDefault(); void ask(input); }} className="flex items-end gap-2 border-t border-border pt-3">
              <Textarea value={input} onChange={(e) => setInput(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void ask(input); } }} placeholder="e.g. Which sectors am I overexposed to?" rows={1} className="min-h-[44px] max-h-32 resize-none" />
              <Button type="submit" size="icon" aria-label="Send" disabled={!input.trim() || sending}><Send /></Button>
            </form>
            <p className="text-[10px] text-muted-foreground">Not investment advice. Figures come from InvestOS calculations on your ledger and market data.</p>
          </CardContent>
        </Card>
        <div className="space-y-4">
          <Card>
            <CardHeader><CardTitle className="flex items-center gap-1.5"><Sparkles className="h-3.5 w-3.5 text-primary" /> Daily brief</CardTitle><CardDescription>{brief.data ? `As of ${timeAgo(brief.data.as_of)}` : ""}</CardDescription></CardHeader>
            <CardContent>
              {brief.isLoading ? <Skeleton className="h-40" /> : <ul className="space-y-2">{brief.data?.insights.map((i, idx) => <li key={idx} className="flex gap-2 text-xs"><Badge variant={i.kind === "fact" ? "info" : i.kind === "estimate" ? "warning" : "muted"} className="h-5 shrink-0 capitalize">{i.kind}</Badge><span className="leading-5">{i.text}</span></li>)}</ul>}
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>How answers are built</CardTitle></CardHeader>
            <CardContent className="space-y-2 text-xs text-muted-foreground">
              <p><b className="text-foreground">Fact</b> – read directly from the analytics engine (returns, allocation, risk, overlap).</p>
              <p><b className="text-foreground">Estimate</b> – scenario and projection outputs, clearly approximate.</p>
              <p><b className="text-foreground">Interpretation</b> – the assistant&apos;s reasoning about those numbers.</p>
              <p>With consent, context is sent to your chosen provider. Without it, the deterministic engine answers locally.</p>
            </CardContent>
          </Card>
        </div>
      </div>

      <Sheet open={histOpen} onOpenChange={setHistOpen}>
        <SheetContent side="right">
          <SheetHeader><SheetTitle>Conversation history</SheetTitle></SheetHeader>
          <ul className="mt-4 divide-y divide-border">
            {convs.data?.items.map((c) => (
              <li key={c.id} className="flex items-center gap-2 py-2">
                <button type="button" onClick={() => { setConvId(c.id); setPending([]); setHistOpen(false); }} className={cn("min-w-0 flex-1 text-left text-sm hover:underline", c.id === convId && "font-semibold")}><p className="truncate">{c.title}</p><p className="text-xs text-muted-foreground">{c.message_count} messages · {timeAgo(c.updated_at)}</p></button>
                <Button variant="ghost" size="icon-sm" aria-label="Delete conversation" onClick={() => del(c.id)}><Trash2 /></Button>
              </li>
            ))}
            {!convs.data?.items.length && <li className="py-6 text-center text-xs text-muted-foreground">No conversations yet.</li>}
          </ul>
        </SheetContent>
      </Sheet>
    </>
  );
}
