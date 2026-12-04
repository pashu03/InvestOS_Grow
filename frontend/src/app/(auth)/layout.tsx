import { Logo } from "@/components/layout/logo";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid min-h-dvh lg:grid-cols-[1.1fr_1fr] 3xl:grid-cols-[1.3fr_1fr]">
      <aside className="relative hidden overflow-hidden bg-[#0d1b2e] text-white lg:flex lg:flex-col lg:justify-between lg:p-12">
        <div className="absolute inset-0 opacity-50 [background:radial-gradient(60%_50%_at_20%_20%,#1c5cab_0%,transparent_60%),radial-gradient(40%_40%_at_90%_90%,#1baf7a_0%,transparent_60%)]" />
        <div className="relative">
          <Logo className="text-white [&_span:last-child]:text-white" />
        </div>
        <div className="relative max-w-md space-y-4">
          <h2 className="text-3xl font-semibold leading-tight 3xl:text-4xl">Your entire portfolio, understood.</h2>
          <p className="text-sm text-white/70 3xl:text-base">Stocks, mutual funds and SIPs from Groww in one place. Deterministic analytics, explainable risk, and an assistant that only ever cites your own numbers.</p>
          <ul className="space-y-2 text-sm text-white/80">
            <li>• XIRR, time-weighted returns and benchmark alpha</li>
            <li>• Health score with factor-level explanations</li>
            <li>• Paper trading before any real order</li>
          </ul>
        </div>
        <p className="relative text-xs text-white/50">Not investment advice. Market data may be delayed.</p>
      </aside>
      <main className="flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-sm 3xl:max-w-md">
          <div className="mb-8 lg:hidden">
            <Logo />
          </div>
          {children}
        </div>
      </main>
    </div>
  );
}
