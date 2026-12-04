import Link from "next/link";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="flex min-h-dvh flex-col items-center justify-center gap-3 p-6 text-center">
      <p className="text-5xl font-semibold tabular">404</p>
      <p className="text-sm text-muted-foreground">That page does not exist.</p>
      <Button asChild><Link href="/overview">Back to Overview</Link></Button>
    </div>
  );
}
