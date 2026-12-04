"use client";

import { useState } from "react";
import { Download, FileSpreadsheet, FileText, Table2 } from "lucide-react";
import { toast } from "sonner";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Skeleton } from "@/components/ui/skeleton";
import { PageHeader, RangeSelector } from "@/components/finance/widgets";
import { api, downloadFile } from "@/lib/api";
import { useQuery } from "@tanstack/react-query";
import { cn } from "@/lib/utils";

const REPORTS: { key: string; label: string; desc: string }[] = [
  { key: "performance", label: "Performance", desc: "Daily value, invested and benchmarks" },
  { key: "holdings", label: "Holdings & P&L", desc: "Every position with unrealised gain" },
  { key: "allocation", label: "Asset allocation", desc: "By asset class, sector and market cap" },
  { key: "risk", label: "Risk analysis", desc: "Volatility, drawdown, Sharpe and health factors" },
  { key: "transactions", label: "Transaction history", desc: "Full ledger for the selected period" },
  { key: "dividends", label: "Dividend income", desc: "Monthly dividend receipts" },
  { key: "capital_gains", label: "Estimated capital gains", desc: "STCG / LTCG estimate with assumptions" },
  { key: "benchmark", label: "Benchmark comparison", desc: "Returns vs NIFTY 50 and SENSEX" },
];

export default function ReportsPage() {
  const [type, setType] = useState("performance");
  const [range, setRange] = useState("1Y");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [busy, setBusy] = useState("");
  const qs = `range=${range}${start ? `&start=${start}` : ""}${end ? `&end=${end}` : ""}`;
  const preview = useQuery({ queryKey: ["reports", type, qs], queryFn: () => api<{ title: string; columns: string[]; rows: Record<string, unknown>[]; summary?: Record<string, unknown> }>(`/reports/${type}?${qs}`) });
  const dl = async (fmt: "csv" | "xlsx" | "pdf") => {
    setBusy(fmt);
    try {
      await downloadFile(`/reports/${type}?format=${fmt}&${qs}`, `investos-${type}.${fmt}`);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy("");
    }
  };
  return (
    <>
      <PageHeader title="Reports & Analytics" description="Professional exports with configurable date ranges." />
      <div className="grid gap-4 xl:grid-cols-[320px_1fr]">
        <Card>
          <CardHeader><CardTitle>Report</CardTitle><CardDescription>Choose a report and a period</CardDescription></CardHeader>
          <CardContent className="space-y-4">
            <ul className="space-y-1">
              {REPORTS.map((r) => <li key={r.key}><button type="button" onClick={() => setType(r.key)} className={cn("w-full rounded-md px-3 py-2 text-left text-sm hover:bg-accent", type === r.key && "bg-accent text-accent-foreground")}><p className="font-medium">{r.label}</p><p className="text-xs text-muted-foreground">{r.desc}</p></button></li>)}
            </ul>
            <div className="space-y-2">
              <Label>Period</Label>
              <RangeSelector value={range} onChange={(r) => { setRange(r); setStart(""); setEnd(""); }} options={["1M", "3M", "6M", "1Y", "3Y", "ALL"]} />
              <div className="grid grid-cols-2 gap-2"><div className="space-y-1"><Label className="text-[10px]">From</Label><Input type="date" value={start} onChange={(e) => setStart(e.target.value)} /></div><div className="space-y-1"><Label className="text-[10px]">To</Label><Input type="date" value={end} onChange={(e) => setEnd(e.target.value)} /></div></div>
            </div>
            <div className="grid grid-cols-3 gap-2">
              <Button variant="outline" onClick={() => dl("csv")} loading={busy === "csv"}><Table2 /> CSV</Button>
              <Button variant="outline" onClick={() => dl("xlsx")} loading={busy === "xlsx"}><FileSpreadsheet /> Excel</Button>
              <Button variant="outline" onClick={() => dl("pdf")} loading={busy === "pdf"}><FileText /> PDF</Button>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="flex-row items-start justify-between gap-2"><div><CardTitle>{preview.data?.title ?? "Preview"}</CardTitle><CardDescription>{preview.data ? `${preview.data.rows.length} rows` : ""}</CardDescription></div><Button size="sm" onClick={() => dl("xlsx")} loading={busy === "xlsx"}><Download /> Download</Button></CardHeader>
          <CardContent>
            {preview.isLoading ? <Skeleton className="h-96" /> : preview.data ? (
              <>
                {preview.data.summary && <div className="mb-3 flex flex-wrap gap-2 text-xs">{Object.entries(preview.data.summary).filter(([, v]) => typeof v !== "object").map(([k, v]) => <span key={k} className="rounded-md bg-muted px-2 py-1"><span className="text-muted-foreground">{k.replace(/_/g, " ")}: </span><b className="tabular">{String(v)}</b></span>)}</div>}
                <Table>
                  <TableHeader><TableRow>{preview.data.columns.map((c) => <TableHead key={c}>{c.replace(/_/g, " ")}</TableHead>)}</TableRow></TableHeader>
                  <TableBody>{preview.data.rows.slice(0, 100).map((r, i) => <TableRow key={i}>{preview.data!.columns.map((c) => <TableCell key={c} className="text-xs">{r[c] === null || r[c] === undefined ? "—" : typeof r[c] === "number" ? (r[c] as number).toLocaleString("en-IN", { maximumFractionDigits: 2 }) : String(r[c])}</TableCell>)}</TableRow>)}</TableBody>
                </Table>
                {preview.data.rows.length > 100 && <p className="mt-2 text-xs text-muted-foreground">Showing first 100 rows; exports contain everything.</p>}
              </>
            ) : null}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
