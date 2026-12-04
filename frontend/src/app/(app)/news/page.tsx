"use client";

import { useState } from "react";
import Link from "next/link";
import { ExternalLink } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { PageHeader, StatTile } from "@/components/finance/widgets";
import { useNews } from "@/lib/queries";
import { cn, formatDate, timeAgo } from "@/lib/utils";

export default function NewsPage() {
  const [scope, setScope] = useState("portfolio");
  const [sentiment, setSentiment] = useState("");
  const news = useNews({ only_portfolio: scope === "portfolio", sentiment: sentiment || undefined, limit: 60 });
  const ps = news.data?.portfolio_sentiment;
  return (
    <>
      <PageHeader title="News & Insights" description="Headlines matched to your holdings and sectors, with sentiment." actions={<Tabs value={scope} onValueChange={setScope}><TabsList><TabsTrigger value="portfolio">My portfolio</TabsTrigger><TabsTrigger value="all">All markets</TabsTrigger></TabsList></Tabs>} />
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        <StatTile label="Portfolio sentiment" loading={news.isLoading} value={ps ? ps.label[0]!.toUpperCase() + ps.label.slice(1) : "—"} sub={ps ? `${ps.articles} relevant articles · score ${ps.score}` : undefined} accent={ps?.label === "positive" ? "gain" : ps?.label === "negative" ? "loss" : "neutral"} />
        <StatTile label="Articles" loading={news.isLoading} value={news.data?.items.length ?? 0} sub={news.data?.is_demo ? "Demo headlines" : "Last 7 days"} />
        <div className="col-span-2 flex items-end">
          <Tabs value={sentiment || "all"} onValueChange={(v) => setSentiment(v === "all" ? "" : v)} className="w-full"><TabsList className="w-full"><TabsTrigger value="all" className="flex-1">All</TabsTrigger><TabsTrigger value="positive" className="flex-1">Positive</TabsTrigger><TabsTrigger value="neutral" className="flex-1">Neutral</TabsTrigger><TabsTrigger value="negative" className="flex-1">Negative</TabsTrigger></TabsList></Tabs>
        </div>
      </div>
      <Card className="mt-4">
        <CardHeader><CardTitle>Headlines</CardTitle><CardDescription>Sentiment is a label on the headline, not a forecast.</CardDescription></CardHeader>
        <CardContent>
          {news.isLoading ? <Skeleton className="h-64" /> : news.isError ? <ErrorState error={news.error} onRetry={() => news.refetch()} /> : !news.data?.items.length ? <EmptyState title="No matching news" description="Try the All markets scope or clear the sentiment filter." /> : (
            <ul className="divide-y divide-border">
              {news.data.items.map((n) => (
                <li key={n.id} className="py-3">
                  <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:gap-3">
                    <div className={cn("hidden sm:block mt-1 h-10 w-1 shrink-0 rounded-full", n.sentiment_label === "positive" ? "bg-gain" : n.sentiment_label === "negative" ? "bg-loss" : "bg-muted-foreground/40")} />
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-medium leading-snug">{n.url ? <a href={n.url} target="_blank" rel="noreferrer" className="hover:underline">{n.title} <ExternalLink className="inline h-3 w-3" /></a> : n.title}</p>
                      <p className="mt-1 text-xs text-muted-foreground">{n.summary}</p>
                      <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[11px] text-muted-foreground">
                        <Badge variant={n.sentiment_label === "positive" ? "gain" : n.sentiment_label === "negative" ? "loss" : "muted"} className="capitalize">{n.sentiment_label}</Badge>
                        {n.relevant_to_portfolio && <Badge variant="info">In your portfolio</Badge>}
                        <span>{n.source} · {timeAgo(n.published_at)} · {formatDate(n.published_at)}</span>
                        {n.tickers.map((t) => <Link key={t} href={`/stocks/${t}`} className="rounded bg-muted px-1.5 py-0.5 font-mono hover:bg-accent">{t}</Link>)}
                      </div>
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </>
  );
}
