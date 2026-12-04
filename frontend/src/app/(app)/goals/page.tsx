"use client";

import { useState } from "react";
import { Flag, Pencil, Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { PageHeader, StatTile } from "@/components/finance/widgets";
import { SimpleLineChart } from "@/components/charts/small-charts";
import { keys, useGoals, useInvalidate } from "@/lib/queries";
import { api, ApiError } from "@/lib/api";
import type { Goal } from "@/lib/types";
import { cn, formatDate, formatINR } from "@/lib/utils";

const TYPE_LABEL: Record<string, string> = { retirement: "Retirement", emergency: "Emergency fund", wealth: "Wealth creation", home: "Home", vehicle: "Vehicle", savings: "Savings", income: "Passive income", education: "Education" };

type Form = { name: string; goal_type: string; target_amount: string; target_date: string; current_amount: string; monthly_contribution: string; expected_return_pct: string; priority: string; notes: string };
const empty: Form = { name: "", goal_type: "wealth", target_amount: "", target_date: "", current_amount: "0", monthly_contribution: "0", expected_return_pct: "12", priority: "2", notes: "" };

function GoalDialog({ open, onOpenChange, goal, types }: { open: boolean; onOpenChange: (o: boolean) => void; goal: Goal | null; types: string[] }) {
  const invalidate = useInvalidate();
  const [f, setF] = useState<Form>(goal ? { name: goal.name, goal_type: goal.goal_type, target_amount: String(goal.target_amount), target_date: goal.target_date, current_amount: String(goal.current_amount), monthly_contribution: String(goal.monthly_contribution), expected_return_pct: String(goal.expected_return_pct), priority: String(goal.priority), notes: goal.notes ?? "" } : empty);
  const [loading, setLoading] = useState(false);
  const set = (k: keyof Form) => (e: React.ChangeEvent<HTMLInputElement>) => setF((x) => ({ ...x, [k]: e.target.value }));
  const submit = async () => {
    setLoading(true);
    const body = { name: f.name, goal_type: f.goal_type, target_amount: Number(f.target_amount), target_date: f.target_date, current_amount: Number(f.current_amount), monthly_contribution: Number(f.monthly_contribution), expected_return_pct: Number(f.expected_return_pct), priority: Number(f.priority), notes: f.notes || null };
    try {
      if (goal) await api(`/goals/${goal.id}`, { method: "PATCH", body });
      else await api("/goals", { body });
      toast.success(goal ? "Goal updated" : "Goal created");
      invalidate(keys.goals, keys.health);
      onOpenChange(false);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Failed");
    } finally {
      setLoading(false);
    }
  };
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader><DialogTitle>{goal ? "Edit goal" : "New financial goal"}</DialogTitle><DialogDescription>Projections use monthly compounding at your expected return.</DialogDescription></DialogHeader>
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="space-y-1 sm:col-span-2"><Label>Name</Label><Input value={f.name} onChange={set("name")} placeholder="e.g. Retirement corpus" /></div>
          <div className="space-y-1"><Label>Type</Label><Select value={f.goal_type} onValueChange={(v) => setF((x) => ({ ...x, goal_type: v }))}><SelectTrigger><SelectValue /></SelectTrigger><SelectContent>{types.map((t) => <SelectItem key={t} value={t}>{TYPE_LABEL[t] ?? t}</SelectItem>)}</SelectContent></Select></div>
          <div className="space-y-1"><Label>Priority</Label><Select value={f.priority} onValueChange={(v) => setF((x) => ({ ...x, priority: v }))}><SelectTrigger><SelectValue /></SelectTrigger><SelectContent><SelectItem value="1">High</SelectItem><SelectItem value="2">Medium</SelectItem><SelectItem value="3">Low</SelectItem></SelectContent></Select></div>
          <div className="space-y-1"><Label>Target amount ₹</Label><Input inputMode="numeric" value={f.target_amount} onChange={set("target_amount")} /></div>
          <div className="space-y-1"><Label>Target date</Label><Input type="date" value={f.target_date} onChange={set("target_date")} /></div>
          <div className="space-y-1"><Label>Already saved ₹</Label><Input inputMode="numeric" value={f.current_amount} onChange={set("current_amount")} /></div>
          <div className="space-y-1"><Label>Monthly contribution ₹</Label><Input inputMode="numeric" value={f.monthly_contribution} onChange={set("monthly_contribution")} /></div>
          <div className="space-y-1"><Label>Expected return % p.a.</Label><Input inputMode="decimal" value={f.expected_return_pct} onChange={set("expected_return_pct")} /></div>
          <div className="space-y-1"><Label>Notes</Label><Input value={f.notes} onChange={set("notes")} /></div>
        </div>
        <DialogFooter><Button variant="outline" onClick={() => onOpenChange(false)}>Cancel</Button><Button onClick={submit} loading={loading} disabled={!f.name || !Number(f.target_amount) || !f.target_date}>{goal ? "Save" : "Create goal"}</Button></DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function GoalCard({ g, onEdit, onDelete }: { g: Goal; onEdit: () => void; onDelete: () => void }) {
  const [expanded, setExpanded] = useState(false);
  return (
    <Card className={cn("flex flex-col", g.status !== "active" && "opacity-60")}>
      <CardHeader className="flex-row items-start justify-between gap-2 pb-2">
        <div className="min-w-0">
          <CardTitle className="truncate">{g.name}</CardTitle>
          <CardDescription>{TYPE_LABEL[g.goal_type] ?? g.goal_type} · by {formatDate(g.target_date)} · {g.months_remaining} months left</CardDescription>
        </div>
        <div className="flex shrink-0 gap-1"><Badge variant={g.on_track ? "gain" : "warning"}>{g.on_track ? "On track" : "Behind"}</Badge><Button variant="ghost" size="icon-sm" aria-label="Edit" onClick={onEdit}><Pencil /></Button><Button variant="ghost" size="icon-sm" aria-label="Delete" onClick={onDelete}><Trash2 /></Button></div>
      </CardHeader>
      <CardContent className="space-y-3">
        <div>
          <div className="flex justify-between text-xs"><span className="tabular font-medium">{formatINR(g.current_amount, { compact: true })}</span><span className="tabular text-muted-foreground">of {formatINR(g.target_amount, { compact: true })}</span></div>
          <Progress value={g.progress_pct} className="mt-1" indicatorClassName={g.on_track ? "bg-gain" : "bg-warning"} />
          <p className="mt-1 text-[11px] text-muted-foreground">{g.progress_pct}% funded · contributing {formatINR(g.monthly_contribution)}/month at {g.expected_return_pct}%</p>
        </div>
        <div className="grid grid-cols-3 gap-2 text-xs">
          <div><p className="text-muted-foreground">Projected</p><p className="tabular font-medium">{formatINR(g.projected_value, { compact: true })}</p></div>
          <div><p className="text-muted-foreground">Shortfall</p><p className={cn("tabular font-medium", g.projected_shortfall > 0 ? "text-loss" : "text-gain")}>{g.projected_shortfall > 0 ? formatINR(g.projected_shortfall, { compact: true }) : "None"}</p></div>
          <div><p className="text-muted-foreground">Needed / month</p><p className="tabular font-medium">{formatINR(g.required_monthly)}</p></div>
        </div>
        <button type="button" onClick={() => setExpanded((e) => !e)} className="text-xs text-primary hover:underline">{expanded ? "Hide projection" : "Show projection"}</button>
        {expanded && (
          <div>
            <SimpleLineChart data={g.path.map((p) => ({ m: `${p.month}m`, v: p.value }))} x="m" y="v" height={140} format={(v) => formatINR(v, { compact: true })} />
            <div className="mt-2 grid grid-cols-3 gap-2 text-[11px] text-muted-foreground"><span>Pessimistic <b className="block text-foreground tabular">{formatINR(g.scenarios.pessimistic, { compact: true })}</b></span><span>Expected <b className="block text-foreground tabular">{formatINR(g.scenarios.expected, { compact: true })}</b></span><span>Optimistic <b className="block text-foreground tabular">{formatINR(g.scenarios.optimistic, { compact: true })}</b></span></div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

export default function GoalsPage() {
  const goals = useGoals();
  const invalidate = useInvalidate();
  const [editing, setEditing] = useState<Goal | null | "new">(null);
  const del = async (g: Goal) => {
    if (!confirm(`Delete goal "${g.name}"?`)) return;
    await api(`/goals/${g.id}`, { method: "DELETE" });
    invalidate(keys.goals, keys.health);
  };
  const s = goals.data?.summary;
  return (
    <>
      <PageHeader title="Financial Goals" description="Plan retirement, emergency funds, big purchases and passive income." actions={<Button size="sm" onClick={() => setEditing("new")}><Plus /> New goal</Button>} />
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        <StatTile label="Active goals" loading={goals.isLoading} value={s?.active ?? 0} sub={`${s?.on_track ?? 0} on track`} />
        <StatTile label="Total target" loading={goals.isLoading} value={formatINR(s?.total_target, { compact: true })} />
        <StatTile label="Saved so far" loading={goals.isLoading} value={formatINR(s?.total_current, { compact: true })} sub={s && s.total_target ? `${((s.total_current / s.total_target) * 100).toFixed(0)}% of target` : undefined} />
        <StatTile label="Monthly commitment" loading={goals.isLoading} value={formatINR(goals.data?.items.filter((g) => g.status === "active").reduce((a, g) => a + g.monthly_contribution, 0))} />
      </div>
      <div className="mt-4">
        {goals.isLoading ? <div className="grid gap-4 md:grid-cols-2 2xl:grid-cols-3">{Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-56" />)}</div> : goals.isError ? <ErrorState error={goals.error} onRetry={() => goals.refetch()} /> : !goals.data?.items.length ? <EmptyState icon={Flag} title="No goals yet" description="Create your first goal to see projections and feed the goal-alignment factor of your health score." action={<Button size="sm" onClick={() => setEditing("new")}><Plus /> New goal</Button>} /> : (
          <div className="grid gap-4 md:grid-cols-2 2xl:grid-cols-3">{goals.data.items.map((g) => <GoalCard key={g.id} g={g} onEdit={() => setEditing(g)} onDelete={() => del(g)} />)}</div>
        )}
      </div>
      {editing && <GoalDialog key={editing === "new" ? "new" : editing.id} open onOpenChange={(o) => !o && setEditing(null)} goal={editing === "new" ? null : editing} types={goals.data?.types ?? Object.keys(TYPE_LABEL)} />}
    </>
  );
}
