"use client";

import { Suspense, useEffect, useId, useState } from "react";
import { useSearchParams } from "next/navigation";
import { usePathname, useRouter } from "@/i18n/navigation";
import { applySavedTheme } from "@/lib/preferences";
import { useLocale, useTranslations } from "next-intl";
import { authService } from "@/services/auth";
import { useAuthStore, useUIStore } from "@/store";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { FormError } from "@/components/ui/form";
import { apiErrorMessage } from "@/lib/api-error";
import { cn } from "@/lib/utils";
import {
  AlertTriangle, ArrowRight, CheckCircle2, Clock3, Eye, EyeOff, Globe, KeyRound, Lock, Mail, Moon, ShieldCheck, Sun, UserPlus, UserRound,
} from "lucide-react";
import { LogoMark } from "@/components/brand/logo";
import { OrgBadge } from "@/components/brand/org-badge";

type Mode = "login" | "forgot" | "reset" | "signup" | "signupDone";

/**
 * Sign-in page. Accessible by design (ISO/IEC 40500 · WCAG 2.x AA): every field has a
 * visible label, errors are announced (role="alert") and tied to their field,
 * keyboard order follows the reading order, and the password can be shown.
 * Security (ISO/IEC 27001): one answer for a wrong name or password, no account hints.
 */
export default function LoginPage() {
  const t = useTranslations("Auth");
  const [mode, setMode] = useState<Mode>("login");
  const [email, setEmail] = useState("");
  const [notice, setNotice] = useState<string | null>(null);
  const go = (m: Mode, message: string | null = null) => { setNotice(message); setMode(m); };

  const heading = { login: t("welcome"), forgot: t("forgotPassword"), reset: t("resetPassword"), signup: t("signupTitle"), signupDone: t("signupDoneTitle") }[mode];
  const sub = { login: t("subtitle"), forgot: t("forgotSubtitle"), reset: t("resetSubtitle"), signup: t("signupSubtitle"), signupDone: "" }[mode];

  return (
    <div className="relative flex min-h-screen bg-slate-950">
      {/* brand panel (large screens) */}
      <aside className="relative hidden w-[44%] max-w-2xl flex-col justify-between overflow-hidden border-e border-white/[0.06] bg-gradient-to-br from-violet-950/70 via-slate-950 to-indigo-950/60 p-12 lg:flex">
        <div className="absolute -top-24 start-[-6rem] h-96 w-96 rounded-full bg-violet-600/20 blur-[120px]" aria-hidden />
        <div className="absolute bottom-0 end-0 h-80 w-80 rounded-full bg-indigo-600/15 blur-[120px]" aria-hidden />
        <div className="relative flex items-center gap-3">
          <LogoMark className="h-11 w-11 text-white" />
          <p className="flex items-center gap-2 text-2xl font-bold text-white" dir="ltr">
            Collex <span className="rounded-md bg-violet-500/20 px-1.5 py-0.5 text-sm font-semibold tracking-wider text-violet-200">HR</span>
          </p>
        </div>
        <div className="relative space-y-8">
          <div className="space-y-3">
            <h2 className="text-4xl font-bold leading-tight text-white">{t("brandHeadline")}</h2>
            <p className="max-w-md text-base leading-relaxed text-slate-300">{t("brandText")}</p>
          </div>
          <ul className="space-y-4">
            {(["brandPoint1", "brandPoint2", "brandPoint3"] as const).map((k) => (
              <li key={k} className="flex items-start gap-3 text-sm text-slate-200">
                <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-violet-300" aria-hidden /> {t(k)}
              </li>
            ))}
          </ul>
        </div>
        <p className="relative flex items-center gap-2 text-xs text-slate-400">
          <ShieldCheck className="h-4 w-4 text-emerald-400" aria-hidden /> {t("securityNote")}
        </p>
      </aside>

      {/* form panel */}
      <main className="relative flex flex-1 flex-col">
        <header className="flex items-center justify-between px-6 py-5 sm:px-10">
          <div className="flex items-center gap-2 lg:invisible">
            <LogoMark className="h-8 w-8 text-white" />
            <span className="text-lg font-bold text-white" dir="ltr">Collex <span className="text-violet-300">HR</span></span>
          </div>
          <div className="flex items-center gap-2">
            <ThemeSwitch />
            <LanguageSwitch />
          </div>
        </header>

        <div className="flex flex-1 items-center justify-center px-6 pb-10 sm:px-10">
          <div className={cn("w-full", mode === "signup" ? "max-w-xl" : "max-w-md")}>
            <OrgBadge variant="login" />
            <div className="mb-7 space-y-1.5">
              <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">{heading}</h1>
              {sub && <p className="text-sm text-slate-400">{sub}</p>}
            </div>

            {notice && (
              <p role="status" className="mb-5 flex items-start gap-2 rounded-xl border border-emerald-500/20 bg-emerald-500/10 p-3 text-sm text-emerald-300">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden /> {notice}
              </p>
            )}

            {mode === "login" && (
              <Suspense fallback={null}>
                <LoginFormView onForgot={() => go("forgot")} />
              </Suspense>
            )}
            {mode === "forgot" && <ForgotView onSent={(e) => { setEmail(e); go("reset", t("codeSent")); }} onBack={() => go("login")} />}
            {mode === "reset" && <ResetView email={email} onDone={() => go("login", t("passwordResetDone"))} onBack={() => go("forgot")} />}
            {mode === "signup" && <SignupView onDone={() => go("signupDone")} onBack={() => go("login")} />}
            {mode === "signupDone" && <SignupDone onBack={() => go("login")} />}

            {mode === "login" && (
              <div className="mt-8 flex items-center justify-between gap-3 rounded-xl border border-white/[0.06] bg-white/[0.02] p-4">
                <div className="flex items-center gap-3">
                  <UserPlus className="h-5 w-5 shrink-0 text-violet-300" aria-hidden />
                  <p className="text-sm text-slate-300">{t("noAccount")}</p>
                </div>
                <Button type="button" variant="outline" size="sm" onClick={() => go("signup")}>{t("signupLink")}</Button>
              </div>
            )}
          </div>
        </div>

        <footer className="flex flex-wrap items-center justify-between gap-2 border-t border-white/[0.04] px-6 py-4 text-xs text-slate-500 sm:px-10">
          <span>Collex HR &copy; {new Date().getFullYear()}</span>
          <span>{t("supportNote")}</span>
        </footer>
      </main>
    </div>
  );
}

/** Light / dark, remembered in this browser (the account's own choice applies after sign-in). */
function ThemeSwitch() {
  const t = useTranslations("Auth");
  const { theme, setTheme } = useUIStore();
  // the saved theme is known only in the browser: draw the icon after mounting
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  const next = theme === "light" ? "dark" : "light";
  return (
    <button type="button" onClick={() => setTheme(next)} aria-label={t(next === "light" ? "lightMode" : "darkMode")} title={t(next === "light" ? "lightMode" : "darkMode")}
      className="flex h-10 w-10 items-center justify-center rounded-lg border border-white/10 text-slate-300 transition-colors hover:bg-white/5 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-500">
      {mounted && (theme === "light" ? <Moon className="h-4 w-4" aria-hidden /> : <Sun className="h-4 w-4" aria-hidden />)}
    </button>
  );
}

function LanguageSwitch() {
  const locale = useLocale();
  const router = useRouter();
  const pathname = usePathname();
  const t = useTranslations("Auth");
  const next = locale === "ar" ? "en" : "ar";
  return (
    <button type="button" onClick={() => router.replace(pathname, { locale: next })} lang={next}
      aria-label={t("switchLanguage")}
      className="flex min-h-10 items-center gap-2 rounded-lg border border-white/10 px-3 text-sm text-slate-300 transition-colors hover:bg-white/5 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-500">
      <Globe className="h-4 w-4" aria-hidden /> {next === "ar" ? "العربية" : "English"}
    </button>
  );
}

/** A labelled field; `error` is announced and linked to the input. */
function LabeledField({ label, hint, error, optional, children }: {
  label: string; hint?: string; error?: string | null; optional?: boolean; children: (props: { id: string; describedBy?: string; invalid: boolean }) => React.ReactNode;
}) {
  const t = useTranslations("Auth");
  const id = useId();
  const describedBy = error ? `${id}-err` : hint ? `${id}-hint` : undefined;
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="flex items-center gap-1.5 text-sm font-medium text-slate-200">
        {label}{optional && <span className="text-xs font-normal text-slate-500">({t("optional")})</span>}
      </label>
      {children({ id, describedBy, invalid: Boolean(error) })}
      {error ? <p id={`${id}-err`} className="text-xs text-red-400">{error}</p> : hint ? <p id={`${id}-hint`} className="text-xs text-slate-500">{hint}</p> : null}
    </div>
  );
}

function PasswordInput({ id, describedBy, invalid, value, onChange, autoComplete, onCaps }: {
  id: string; describedBy?: string; invalid?: boolean; value: string; onChange: (v: string) => void; autoComplete: string; onCaps?: (on: boolean) => void;
}) {
  const t = useTranslations("Auth");
  const [show, setShow] = useState(false);
  const caps = (e: React.KeyboardEvent<HTMLInputElement>) => onCaps?.(e.getModifierState?.("CapsLock") ?? false);
  return (
    <div className="relative">
      <Lock className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" aria-hidden />
      <Input id={id} type={show ? "text" : "password"} allow="noArabic" required value={value} onChange={(e) => onChange(e.target.value)}
        autoComplete={autoComplete} dir="ltr" aria-describedby={describedBy} aria-invalid={invalid} onKeyUp={caps} onKeyDown={caps}
        className={cn("h-11 pe-11 ps-10", invalid && "border-red-500/60")} />
      <button type="button" onClick={() => setShow(!show)} aria-pressed={show} aria-label={show ? t("hidePassword") : t("showPassword")}
        className="absolute end-1.5 top-1/2 flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-md text-slate-400 hover:bg-white/5 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-500">
        {show ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
      </button>
    </div>
  );
}

function CapsWarning({ on }: { on: boolean }) {
  const t = useTranslations("Auth");
  if (!on) return null;
  return <p role="status" className="flex items-center gap-1.5 text-xs text-amber-300"><AlertTriangle className="h-3.5 w-3.5" aria-hidden /> {t("capsLockOn")}</p>;
}

function SubmitButton({ busy, children }: { busy: boolean; children: React.ReactNode }) {
  return (
    <Button type="submit" className="h-11 w-full" size="lg" disabled={busy} aria-busy={busy}>
      {busy ? <span className="h-5 w-5 animate-spin rounded-full border-2 border-white border-t-transparent" aria-hidden /> : children}
    </Button>
  );
}

function LoginFormView({ onForgot }: { onForgot: () => void }) {
  const t = useTranslations("Auth");
  const router = useRouter();
  const params = useSearchParams();
  const { setUser } = useAuthStore();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [caps, setCaps] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!identifier.trim() || !password) return setError(t("fillBoth"));
    setBusy(true);
    setError(null);
    try {
      const tokens = await authService.login({ email: identifier.trim(), password });
      const profile = tokens.user ?? (await authService.getProfile());
      setUser(profile);
      // the account's last language and appearance come back with it
      applySavedTheme(profile);
      // (an account that never saved its web preferences keeps this page's language)
      const locale = profile.preferred_theme ? profile.preferred_language : undefined;
      if (profile.must_change_password) router.push("/dashboard/settings?must_change=1", { locale });
      else router.push(params.get("redirect") || "/dashboard", { locale });
    } catch (err) {
      setError(apiErrorMessage(err, t("invalidCredentials")));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="space-y-5" noValidate>
      <FormError message={error} />
      <LabeledField label={t("loginIdentifier")} hint={t("identifierHint")}>
        {({ id, describedBy }) => (
          <div className="relative">
            <Mail className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" aria-hidden />
            <Input id={id} value={identifier} onChange={(e) => setIdentifier(e.target.value)} autoComplete="username" dir="ltr" autoFocus
              required aria-describedby={describedBy} className="h-11 ps-10" placeholder="name@company.com · 01xxxxxxxxx · ITD-00042" />
          </div>
        )}
      </LabeledField>
      <div className="space-y-1.5">
        <LabeledField label={t("password")}>
          {(p) => <PasswordInput {...p} value={password} onChange={setPassword} autoComplete="current-password" onCaps={setCaps} />}
        </LabeledField>
        <CapsWarning on={caps} />
        <div className="flex justify-end">
          <button type="button" onClick={onForgot} className="rounded text-sm text-violet-300 hover:text-violet-200 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-500">
            {t("forgotPassword")}
          </button>
        </div>
      </div>
      <SubmitButton busy={busy}>{t("signIn")} <ArrowRight className="h-4 w-4 rtl:rotate-180" aria-hidden /></SubmitButton>
    </form>
  );
}

function ForgotView({ onSent, onBack }: { onSent: (email: string) => void; onBack: () => void }) {
  const t = useTranslations("Auth");
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  return (
    <form
      className="space-y-5"
      onSubmit={async (e) => {
        e.preventDefault();
        setBusy(true);
        setError(null);
        try {
          await authService.forgotPassword(email);
          onSent(email);
        } catch (err) {
          setError(apiErrorMessage(err));
        } finally {
          setBusy(false);
        }
      }}
    >
      <FormError message={error} />
      <LabeledField label={t("loginIdentifier")} hint={t("forgotHint")}>
        {({ id, describedBy }) => <Input id={id} required value={email} onChange={(e) => setEmail(e.target.value)} dir="ltr" autoComplete="username" aria-describedby={describedBy} className="h-11" autoFocus />}
      </LabeledField>
      <SubmitButton busy={busy}>{t("sendCode")}</SubmitButton>
      <BackLink onBack={onBack} />
    </form>
  );
}

function ResetView({ email, onDone, onBack }: { email: string; onDone: () => void; onBack: () => void }) {
  const t = useTranslations("Auth");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  return (
    <form
      className="space-y-5"
      onSubmit={async (e) => {
        e.preventDefault();
        setBusy(true);
        setError(null);
        try {
          await authService.resetPassword(email, code, password);
          onDone();
        } catch (err) {
          setError(apiErrorMessage(err));
        } finally {
          setBusy(false);
        }
      }}
    >
      <FormError message={error} />
      <LabeledField label={t("code")}>
        {({ id }) => (
          <div className="relative">
            <KeyRound className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" aria-hidden />
            <Input id={id} required inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} className="h-11 ps-10 font-mono tracking-[0.5em]" dir="ltr" autoFocus />
          </div>
        )}
      </LabeledField>
      <LabeledField label={t("newPassword")} hint={t("passwordRules")}>
        {(p) => <PasswordInput {...p} value={password} onChange={setPassword} autoComplete="new-password" />}
      </LabeledField>
      <SubmitButton busy={busy}>{t("resetPassword")}</SubmitButton>
      <button type="button" onClick={onBack} className="w-full text-center text-sm text-slate-400 hover:text-white">{t("resendCode")}</button>
    </form>
  );
}

function BackLink({ onBack }: { onBack: () => void }) {
  const t = useTranslations("Auth");
  return (
    <button type="button" onClick={onBack} className="flex w-full items-center justify-center gap-1.5 rounded py-1 text-sm text-slate-400 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-500">
      <ArrowRight className="h-4 w-4 rotate-180 rtl:rotate-0" aria-hidden /> {t("backToLogin")}
    </button>
  );
}

/** Password strength for the person choosing it (the server has the final say). */
function strength(p: string) {
  let s = 0;
  if (p.length >= 10) s++;
  if (p.length >= 14) s++;
  if (/[a-z]/.test(p) && /[A-Z]/.test(p)) s++;
  if (/\d/.test(p)) s++;
  if (/[^A-Za-z0-9]/.test(p)) s++;
  return Math.min(4, s);
}

const EMPTY_SIGNUP = { first_name: "", last_name: "", phone_number: "", email: "", national_id: "", job_note: "", password: "", confirm_password: "" };

/** Ask for an account: it waits for HR, who accept it (and add the employee) or reject it. */
function SignupView({ onDone, onBack }: { onDone: () => void; onBack: () => void }) {
  const t = useTranslations("Auth");
  const [f, setF] = useState(EMPTY_SIGNUP);
  const [agree, setAgree] = useState(false);
  const [caps, setCaps] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const set = (k: keyof typeof EMPTY_SIGNUP, v: string) => { setF((x) => ({ ...x, [k]: v })); setFieldErrors((e) => ({ ...e, [k]: "" })); };
  const mismatch = Boolean(f.confirm_password) && f.password !== f.confirm_password;
  const level = strength(f.password);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (mismatch || !agree) return;
    setBusy(true);
    setError(null);
    setFieldErrors({});
    try {
      await authService.signup(f);
      onDone();
    } catch (err) {
      const details = (err as { response?: { data?: { error?: { details?: Record<string, string[] | string> } } } }).response?.data?.error?.details ?? {};
      setFieldErrors(Object.fromEntries(Object.entries(details).map(([k, v]) => [k, Array.isArray(v) ? v[0] : String(v)])));
      setError(apiErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const text = (k: keyof typeof EMPTY_SIGNUP, label: string, opts: { optional?: boolean; hint?: string; type?: string; dir?: "ltr"; autoComplete?: string; inputMode?: "numeric" | "tel" | "email"; maxLength?: number; icon?: React.ElementType } = {}) => (
    <LabeledField label={label} hint={opts.hint} error={fieldErrors[k]} optional={opts.optional}>
      {({ id, describedBy, invalid }) => (
        <div className="relative">
          {opts.icon && <opts.icon className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" aria-hidden />}
          <Input id={id} type={opts.type ?? "text"} required={!opts.optional} value={f[k]} onChange={(e) => set(k, e.target.value)}
            dir={opts.dir} autoComplete={opts.autoComplete} inputMode={opts.inputMode} maxLength={opts.maxLength}
            aria-describedby={describedBy} aria-invalid={invalid} className={cn("h-11", opts.icon && "ps-10", invalid && "border-red-500/60")} />
        </div>
      )}
    </LabeledField>
  );

  return (
    <form onSubmit={submit} className="space-y-5">
      <FormError message={error} />
      <fieldset className="grid gap-4 sm:grid-cols-2">
        <legend className="sr-only">{t("signupPersonal")}</legend>
        {text("first_name", t("firstName"), { autoComplete: "given-name", icon: UserRound })}
        {text("last_name", t("lastName"), { autoComplete: "family-name" })}
        {text("phone_number", t("mobile"), { type: "tel", dir: "ltr", autoComplete: "tel", inputMode: "tel", hint: t("mobileHint") })}
        {text("email", t("email"), { type: "email", dir: "ltr", autoComplete: "email", inputMode: "email", optional: true })}
        {text("national_id", t("nationalId"), { dir: "ltr", inputMode: "numeric", maxLength: 14, optional: true })}
        {text("job_note", t("jobNote"), { optional: true, hint: t("jobNoteHint") })}
      </fieldset>
      <fieldset className="grid gap-4 sm:grid-cols-2">
        <legend className="sr-only">{t("password")}</legend>
        <div className="space-y-1.5">
          <LabeledField label={t("password")} error={fieldErrors.password} hint={t("passwordRules")}>
            {(p) => <PasswordInput {...p} value={f.password} onChange={(v) => set("password", v)} autoComplete="new-password" onCaps={setCaps} />}
          </LabeledField>
          {f.password && (
            <div className="flex items-center gap-2" aria-live="polite">
              <div className="flex flex-1 gap-1" aria-hidden>
                {[0, 1, 2, 3].map((i) => (
                  <span key={i} className={cn("h-1 flex-1 rounded-full", i < level ? ["bg-red-500", "bg-amber-500", "bg-lime-500", "bg-emerald-500"][level - 1] : "bg-white/10")} />
                ))}
              </div>
              <span className="text-[11px] text-slate-400">{t(`strength${level}`)}</span>
            </div>
          )}
          <CapsWarning on={caps} />
        </div>
        <LabeledField label={t("confirmPassword")} error={mismatch ? t("passwordsDontMatch") : fieldErrors.confirm_password}>
          {(p) => <PasswordInput {...p} value={f.confirm_password} onChange={(v) => set("confirm_password", v)} autoComplete="new-password" />}
        </LabeledField>
      </fieldset>
      <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-white/[0.06] bg-white/[0.02] p-3 text-sm text-slate-300">
        <input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} required className="mt-0.5 h-4 w-4 shrink-0 accent-violet-500" />
        <span>{t("signupConsent")}</span>
      </label>
      <p className="flex items-start gap-2 text-xs text-slate-500"><Clock3 className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden /> {t("signupReviewNote")}</p>
      <SubmitButton busy={busy}>{t("signupSubmit")}</SubmitButton>
      <BackLink onBack={onBack} />
    </form>
  );
}

function SignupDone({ onBack }: { onBack: () => void }) {
  const t = useTranslations("Auth");
  return (
    <div className="space-y-6" role="status">
      <div className="flex items-start gap-4 rounded-2xl border border-emerald-500/20 bg-emerald-500/[0.06] p-5">
        <CheckCircle2 className="h-7 w-7 shrink-0 text-emerald-400" aria-hidden />
        <div className="space-y-1">
          <p className="font-semibold text-white">{t("signupDoneTitle")}</p>
          <p className="text-sm text-slate-300">{t("signupDoneText")}</p>
        </div>
      </div>
      <ol className="space-y-3">
        {(["signupStep1", "signupStep2", "signupStep3"] as const).map((k, i) => (
          <li key={k} className="flex items-start gap-3 text-sm text-slate-300">
            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-violet-500/15 text-xs font-semibold text-violet-200">{i + 1}</span>
            {t(k)}
          </li>
        ))}
      </ol>
      <Button type="button" variant="outline" className="h-11 w-full" onClick={onBack}>{t("backToLogin")}</Button>
    </div>
  );
}
