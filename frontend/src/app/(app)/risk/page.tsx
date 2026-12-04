"use client";

import { useState } from "react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/states";
import { InfoTip } from "@/components/ui/tooltip";
import { PageHeader, Pnl, RangeSelector, StatTile } from "@/components/finance/widgets";
import { HealthGauge, SimpleLineChart } from "@/components/charts/small-charts";
import { keys, useHealth, useInvalidate, usePresets, useRiskMetrics, useScenario } from "@/lib/queries";
import { api, ApiError } from "@/lib/api";
import type { HealthFactor, Scenario } from "@/lib/types";
import { cn, formatINR, formatNumber, formatPct } from "@/lib/utils";

function FactorRow({ f }: { f: HealthFactor }) {
  const color = f.score >= 70 ? "bg-gain" : f.score >= 50 ? "bg-warning" : "bg-loss";
  return (
    <li className="py-3">
      <div className="flex items-center justify-between gap-2 text-sm">
        <span className="font-medium">{f.label}</span>
        <span className="tabular text-muted-foreground">weight {(f.weight * 100).toFixed(0)}% · <b className="text-foreground">{f.score.toFixed(0)}</b></span>
      </div>
      <Progress value={f.score} className="mt-1.5 h-1.5" indicatorClassName={color} />
      <p className="mt-1.5 text-xs text-muted-foreground">{f.explanation}</p>
    </li>
  );
}

function ScenarioView({ data }: { data?: Scenario; loading?: boolean }) {
  if (!data) return <Skeleton className="h-64" />;
  return (
    <>
      <div className="grid grid-cols-3 gap-3">
        <div><p className="text-[11px] uppercase tracking-wide text-muted-foreground">Value now</p><p className="text-lg font-semibold tabular">{formatINR(data.portfolio_value, { compact: true })}</p></div>
        <div><p className="text-[11px] uppercase tracking-wide text-muted-foreground">Estimated impact</p><Pnl value={data.estimated_impact} pct={data.estimated_impact_pct} compact className="text-lg font-semibold" showIcon={false} /></div>
        <div><p className="text-[11px] uppercase tracking-wide text-muted-foreground">Value after</p><p className="text-lg font-semibold tabular">{formatINR(data.value_after, { compact: true })}</p></div>
      </div>
      <Table className="mt-4">
        <TableHeader><TableRow><TableHead>Holding</TableHead><TableHead className="text-right">Value</TableHead><TableHead className="text-right">Impact</TableHead><TableHead className="text-right hidden sm:table-cell">After</TableHead></TableRow></TableHeader>
        <TableBody>{data.positions.slice(0, 12).map((p) => <TableRow key={p.symbol}><TableCell className="font-medium">{p.symbol}</TableCell><TableCell className="text-right">{formatINR(p.value, { compact: true })}</TableCell><TableCell className="text-right"><Pnl value={p.impact_value} pct={p.impact_pct} compact showIcon={false} /></TableCell><TableCell className="text-right hidden sm:table-cell">{formatINR(p.value_after, { compact: true })}</TableCell></TableRow>)}</TableBody>
      </Table>
      <p className="mt-2 text-[11px] text-muted-foreground">{data.disclaimer}</p>
    </>
  );
}

export default function RiskPage() {
  const [range, setRange] = useState("1Y");
  const [preset, setPreset] = useState("market_crash_20");
  const [custom, setCustom] = useState<Scenario | null>(null);
  const [shock, setShock] = useState("-15");
  const health = useHealth();
  const metrics = useRiskMetrics(range);
  const presets = usePresets();
  const scenario = useScenario(preset);
  const invalidate = useInvalidate();
  const [weights, setWeights] = useState<Record<string, number> | null>(null);
  const r = metrics.data?.risk;

  const runCustom = async () => {
    try {
      setCustom(await api<Scenario>("/risk/scenarios/custom", { body: { label: `Market ${Number(shock) >= 0 ? "+" : ""}${shock}%`, shock_pct: Number(shock) } }));
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Failed");
    }
  };
  const saveWeights = async () => {
    if (!weights) return;
    try {
      await api("/risk/health/weights", { method: "PUT", body: { weights } });
      toast.success("Weights saved");
      invalidate(keys.health);
      setWeights(null);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Failed");
    }
  };

  return (
    <>
      <PageHeader title="Risk Analysis" description="Health score, volatility, drawdowns and stress tests." actions={<RangeSelector value={range} onChange={setRange} options={["3M", "6M", "1Y", "3Y", "ALL"]} />} />
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4 2xl:grid-cols-6">
        <StatTile label="Volatility (ann.)" loading={metrics.isLoading} value={r?.volatility_pct != null ? `${r.volatility_pct}%` : "—"} hint="Standard deviation of daily returns, annualised." />
        <StatTile label="Max drawdown" loading={metrics.isLoading} value={r ? formatPct(r.max_drawdown_pct, { sign: false }) : "—"} sub={r ? (r.recovered ? "Recovered" : "Not yet recovered") : undefined} accent="loss" />
        <StatTile label="Sharpe" loading={metrics.isLoading} value={formatNumber(r?.sharpe)} hint="Excess return per unit of total risk (6.5% risk-free)." />
        <StatTile label="Sortino" loading={metrics.isLoading} value={formatNumber(r?.sortino)} hint="Excess return per unit of downside risk." />
        <StatTile label="Beta vs NIFTY" loading={metrics.isLoading} value={formatNumber(r?.beta)} hint="Sensitivity to NIFTY 50 moves; 1.0 moves with the index." />
        <StatTile label="1-day VaR 95%" loading={metrics.isLoading} value={r?.var_95_pct != null ? `${r.var_95_pct}%` : "—"} hint="Historical loss not exceeded on 95% of days." />
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-3">
        <Card>
          <CardHeader><CardTitle>Portfolio health</CardTitle><CardDescription>Weighted blend of eight explainable factors</CardDescription></CardHeader>
          <CardContent>
            {health.isLoading ? <Skeleton className="mx-auto h-40 w-40 rounded-full" /> : health.isError ? <ErrorState error={health.error} compact /> : (
              <>
                <HealthGauge score={health.data!.score} grade={health.data!.grade} size={160} />
                <div className="mt-3 flex items-center justify-center gap-2 text-xs"><span className="text-muted-foreground">Risk level</span><Badge variant={health.data!.risk_level === "low" ? "gain" : health.data!.risk_level === "moderate" ? "info" : "loss"} className="capitalize">{health.data!.risk_level.replace("_", " ")}</Badge></div>
                {health.data!.history.length > 2 && <div className="mt-4"><p className="mb-1 text-[11px] uppercase tracking-wide text-muted-foreground">Score history (90d)</p><SimpleLineChart data={health.data!.history.map((h) => ({ d: h.date.slice(5), s: h.score }))} x="d" y="s" height={120} domain={[0, 100]} /></div>}
              </>
            )}
          </CardContent>
        </Card>
        <Card className="xl:col-span-2">
          <CardHeader className="flex-row items-start justify-between gap-2">
            <div><CardTitle>Score breakdown</CardTitle><CardDescription>Each factor scores 0–100; weights are configurable</CardDescription></div>
            {weights ? <div className="flex gap-2"><Button size="sm" variant="outline" onClick={() => setWeights(null)}>Cancel</Button><Button size="sm" onClick={saveWeights}>Save weights</Button></div> : <Button size="sm" variant="outline" onClick={() => setWeights(Object.fromEntries((health.data?.factors ?? []).map((f) => [f.key, Math.round(f.weight * 100)])))}>Adjust weights</Button>}
          </CardHeader>
          <CardContent>
            {health.isLoading ? <Skeleton className="h-64" /> : weights ? (
              <div className="grid gap-3 sm:grid-cols-2">
                {health.data!.factors.map((f) => <div key={f.key} className="space-y-1"><Label className="flex justify-between">{f.label}<span className="tabular text-muted-foreground">{weights[f.key]}%</span></Label><input type="range" min={0} max={40} value={weights[f.key]} onChange={(e) => setWeights((w) => ({ ...w!, [f.key]: Number(e.target.value) }))} className="w-full accent-[var(--primary)]" aria-label={`${f.label} weight`} /></div>)}
              </div>
            ) : <ul className="divide-y divide-border">{health.data!.factors.map((f) => <FactorRow key={f.key} f={f} />)}</ul>}
          </CardContent>
        </Card>
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader><CardTitle>Scenario analysis <InfoTip text="Beta-weighted estimates. Sector scenarios apply the shock to that sector and 15% spill-over to other equities; rate scenarios use duration-like sensitivities." /></CardTitle><CardDescription>What a shock would do to today&apos;s portfolio</CardDescription></CardHeader>
          <CardContent>
            <Tabs value={custom ? "custom" : preset} onValueChange={(v) => { if (v !== "custom") { setCustom(null); setPreset(v); } }}>
              <TabsList className="h-auto flex-wrap">
                {presets.data?.presets.map((p) => <TabsTrigger key={p.key} value={p.key} className="py-1.5">{p.label}</TabsTrigger>)}
                <TabsTrigger value="custom" className="py-1.5" onClick={() => void runCustom()}>Custom</TabsTrigger>
              </TabsList>
              {presets.data?.presets.map((p) => <TabsContent key={p.key} value={p.key}>{preset === p.key && <ScenarioView data={scenario.data} />}</TabsContent>)}
              <TabsContent value="custom">
                <div className="mb-4 flex flex-wrap items-end gap-2">
                  <div className="space-y-1"><Label>Market move %</Label><Input inputMode="decimal" value={shock} onChange={(e) => setShock(e.target.value)} className="w-32" /></div>
                  <Button onClick={runCustom}>Run</Button>
                </div>
                {custom && <ScenarioView data={custom} />}
              </TabsContent>
            </Tabs>
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Concentration</CardTitle><CardDescription>Guardrails: 20% per position, 35% per sector</CardDescription></CardHeader>
          <CardContent>
            {metrics.isLoading ? <Skeleton className="h-48" /> : metrics.data ? (
              <div className="space-y-3 text-sm">
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div><p className="text-muted-foreground">Top 5 share</p><p className="text-lg font-semibold tabular">{metrics.data.concentration.top_n_pct.toFixed(1)}%</p></div>
                  <div><p className="text-muted-foreground">Effective positions</p><p className="text-lg font-semibold tabular">{metrics.data.concentration.effective_positions}</p></div>
                  <div><p className="text-muted-foreground">Largest</p><p className="font-medium">{metrics.data.concentration.largest_position?.symbol} · {metrics.data.concentration.largest_position?.pct.toFixed(1)}%</p></div>
                  <div><p className="text-muted-foreground">Diversification</p><p className="text-lg font-semibold tabular">{metrics.data.diversification.score}/100</p></div>
                </div>
                {metrics.data.concentration.warnings.length ? <ul className="space-y-1.5">{metrics.data.concentration.warnings.map((w) => <li key={w.type + w.label} className={cn("rounded-md px-3 py-2 text-xs", "bg-[color-mix(in_oklab,var(--warning)_12%,transparent)]")}>{w.message}</li>)}</ul> : <p className="rounded-md bg-gain-soft px-3 py-2 text-xs text-gain">No guardrail breaches.</p>}
                {metrics.data.capture && <p className="text-xs text-muted-foreground">Up-capture {metrics.data.capture.up_capture ?? "—"}% · Down-capture {metrics.data.capture.down_capture ?? "—"}% vs NIFTY 50</p>}
              </div>
            ) : null}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
