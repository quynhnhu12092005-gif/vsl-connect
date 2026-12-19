import { FormEvent, useEffect, useRef, useState } from 'react';
import { Navigate, useLocation, useNavigate, useOutletContext } from 'react-router-dom';
import { takeRoomReturn } from '../features/rooms/roomApi';
import { takeLearningReturn } from '../features/learning/Progress';
import { GoogleAction, GoogleError } from '../components/auth/GoogleActions';
import type { SiteSession } from '../components/layout/AppShell';
import { AccountProfile } from '../features/account/AccountProfile';
import { GoogleVerification } from '../features/account/GoogleVerification';
import {
  type RegistrationChallenge,
  cancelRegistration,
  getRegistrationPending,
  login,
  logout,
  register,
  resendRegistrationCode,
  verifyRegistration,
} from '../services/adminApi';

export function LoginPage({ profile = false }: { profile?: boolean }) {
  const navigate = useNavigate();
  const { search } = useLocation();
  const { session, loading, sessionError, retrySession, setSession } = useOutletContext<SiteSession>();
  const hasSession = session !== null;
  const [googlePending, setGooglePending] = useState(() => new URLSearchParams(window.location.search).get('google_pending') === '1');
  const [registrationChallenge, setRegistrationChallenge] = useState<RegistrationChallenge | null>(null);
  const initialLookup = useRef<AbortController | null>(null);
  const redirected = useRef(false);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [verificationCode, setVerificationCode] = useState('');
  const [registering, setRegistering] = useState(false);
  const [success, setSuccess] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (profile || !hasSession || googlePending || redirected.current) return;
    redirected.current = true;
    const roomDestination = takeRoomReturn();
    navigate(takeLearningReturn() ?? roomDestination ?? '/', { replace: true });
  }, [profile, hasSession, googlePending, navigate]);

  useEffect(() => {
    if (profile || hasSession || googlePending) return;
    const lookup = new AbortController();
    initialLookup.current = lookup;
    const { signal } = lookup;

    void getRegistrationPending(signal)
      .then((challenge) => {
        if (signal.aborted) return;
        setRegistrationChallenge(challenge);
        setRegistering(false);
      })
      .catch(() => {});

    return () => lookup.abort();
  }, [profile, hasSession, googlePending]);

  useEffect(() => {
    if (!registrationChallenge) return;
    const timer = window.setInterval(() => {
      setRegistrationChallenge((challenge) => challenge && {
        ...challenge,
        expires_in: Math.max(0, challenge.expires_in - 1),
        resend_after: Math.max(0, challenge.resend_after - 1),
      });
    }, 1000);
    return () => window.clearInterval(timer);
  }, [registrationChallenge !== null]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      if (registering) {
        if (!displayName.trim()) {
          setError('Vui lòng nhập tên hiển thị.');
          return;
        }
        if (password !== confirmPassword) {
          setError('Mật khẩu xác nhận không khớp.');
          return;
        }
        initialLookup.current?.abort();
        const challenge = await register(displayName.trim(), email, password);
        setRegistrationChallenge(challenge);
        setRegistering(false);
        setConfirmPassword('');
      } else {
        initialLookup.current?.abort();
        setSession(await login(email, password));
        setSuccess('');
      }
      setPassword('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể đăng nhập.');
    } finally {
      setBusy(false);
    }
  }

  async function confirmRegistration(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!registrationChallenge) return;
    setBusy(true);
    setError('');
    initialLookup.current?.abort();
    try {
      const updated = await verifyRegistration(verificationCode, registrationChallenge.csrf_token);
      setSession(updated);
      setRegistrationChallenge(null);
      setVerificationCode('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể xác thực email.');
    } finally {
      setBusy(false);
    }
  }

  async function resendRegistration() {
    if (!registrationChallenge) return;
    setBusy(true);
    setError('');
    try {
      setRegistrationChallenge(await resendRegistrationCode(registrationChallenge.csrf_token));
      setVerificationCode('');
      setSuccess('Đã gửi mã xác thực mới.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể gửi lại mã xác thực.');
    } finally {
      setBusy(false);
    }
  }

  async function abandonRegistration() {
    if (!registrationChallenge) return;
    setBusy(true);
    try {
      await cancelRegistration(registrationChallenge.csrf_token);
      setRegistrationChallenge(null);
      setVerificationCode('');
      setRegistering(true);
      setSuccess('Đã hủy yêu cầu đăng ký.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thể hủy yêu cầu đăng ký.');
    } finally {
      setBusy(false);
    }
  }

  async function signOut() {
    if (!session) return;
    initialLookup.current?.abort();
    try {
      await logout(session.csrf_token);
      setSession(null);
    } catch {
      setError('Không thể đăng xuất. Vui lòng thử lại.');
    }
  }

  if (googlePending) return (
    <div className="mx-auto max-w-xl px-5 py-10">
      <GoogleVerification onVerified={updated => {
        initialLookup.current?.abort();
        setSession(updated);
        setGooglePending(false);
      }} onCancel={() => setGooglePending(false)} />
    </div>
  );
  if (profile && session) return <AccountProfile session={session} onSessionChange={setSession} onSignOut={signOut} error={error} />;
  if (profile && sessionError && !loading) return (
    <div className="mx-auto max-w-md px-4 py-12 text-center">
      <p role="alert">Chưa kiểm tra được phiên đăng nhập.</p>
      <button type="button" onClick={retrySession} className="mt-4 rounded-xl bg-primary px-4 py-3 text-on-primary">Thử lại</button>
    </div>
  );
  if (profile && !loading) return <Navigate to={{ pathname: '/dang-nhap', search }} replace />;
  if (profile || hasSession || (loading && new URLSearchParams(search).get('google_success') === '1')) return null;
  if (registrationChallenge) return (
    <div className="mx-auto max-w-md px-4 py-12">
      <section className="rounded-3xl border border-surface-container bg-surface-container-lowest p-6 shadow-lift sm:p-8">
        <h1 className="text-headline-xl">Xác thực email</h1>
        <p className="mt-3 text-body-md text-on-surface-variant">Mã gồm 6 chữ số đã được gửi tới <strong>{registrationChallenge.email}</strong>. Mã có hiệu lực trong {Math.ceil(registrationChallenge.expires_in / 60)} phút.</p>
        {error && <p role="alert" className="mt-4 rounded-xl bg-error-container p-3 text-body-sm text-error">{error}</p>}
        {success && <p role="status" className="mt-4 rounded-xl bg-secondary-container p-3 text-body-sm text-on-secondary-container">{success}</p>}
        <form onSubmit={confirmRegistration}>
          <label className="mt-6 block text-label-md">
            Mã xác thực
            <input required autoFocus inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} value={verificationCode} onChange={(event) => setVerificationCode(event.target.value.replace(/\D/g, ''))}
              className="mt-2 w-full rounded-xl border border-outline-variant bg-surface-container-lowest px-3 py-2.5 text-body-md transition-colors focus:border-primary" />
          </label>
          <button disabled={busy || verificationCode.length !== 6 || registrationChallenge.expires_in === 0} type="submit" className="mt-6 w-full rounded-xl bg-primary p-3 text-label-md text-on-primary transition-colors hover:bg-primary-container disabled:opacity-60">
            {busy ? 'Đang xác thực...' : 'Xác thực và tạo tài khoản'}
          </button>
        </form>
        <div className="mt-4 flex items-center justify-between gap-4 text-body-sm">
          <button type="button" disabled={busy || registrationChallenge.resend_after > 0 || registrationChallenge.expires_in === 0} onClick={() => void resendRegistration()} className="text-primary underline disabled:opacity-60">
            {registrationChallenge.resend_after > 0 ? `Gửi lại sau ${registrationChallenge.resend_after}s` : 'Gửi lại mã'}
          </button>
          <button type="button" disabled={busy} onClick={() => void abandonRegistration()} className="text-on-surface-variant underline disabled:opacity-60">Hủy đăng ký</button>
        </div>
      </section>
    </div>
  );

  return (
    <div className="mx-auto max-w-md px-4 py-12">
      <section className="rounded-3xl border border-surface-container bg-surface-container-lowest p-6 shadow-lift sm:p-8">
        <h1 className="text-headline-xl">{registering ? 'Đăng ký tài khoản' : 'Đăng nhập'}</h1>
        <GoogleError />
        {error && <p role="alert" className="mt-4 rounded-xl bg-error-container p-3 text-body-sm text-error">{error}</p>}
        {success && <p role="status" className="mt-4 rounded-xl bg-secondary-container p-3 text-body-sm text-on-secondary-container">{success}</p>}

        {(
          <form onSubmit={submit}>
            {registering && (
              <label className="mt-6 block text-label-md">
                Tên hiển thị
                <input required maxLength={120} autoComplete="name" value={displayName} onChange={(e) => setDisplayName(e.target.value)}
                  className="mt-2 w-full rounded-xl border border-outline-variant bg-surface-container-lowest px-3 py-2.5 text-body-md transition-colors focus:border-primary" />
              </label>
            )}
            <label className="mt-6 block text-label-md">
              Email
              <input
                required
                type="email"
                maxLength={320}
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="mt-2 w-full rounded-xl border border-outline-variant bg-surface-container-lowest px-3 py-2.5 text-body-md transition-colors focus:border-primary"
              />
            </label>
            <label className="mt-4 block text-label-md">
              Mật khẩu
              <input
                required
                type="password"
                autoComplete={registering ? 'new-password' : 'current-password'}
                minLength={registering ? 12 : 1}
                maxLength={128}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="mt-2 w-full rounded-xl border border-outline-variant bg-surface-container-lowest px-3 py-2.5 text-body-md transition-colors focus:border-primary"
              />
            </label>
            {registering && (
              <>
                <p className="mt-2 text-body-sm text-on-surface-variant">Mật khẩu cần từ 12 đến 128 ký tự.</p>
                <label className="mt-4 block text-label-md">
                  Xác nhận mật khẩu
                  <input required type="password" autoComplete="new-password" minLength={12} maxLength={128} value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)}
                    className="mt-2 w-full rounded-xl border border-outline-variant bg-surface-container-lowest px-3 py-2.5 text-body-md transition-colors focus:border-primary" />
                </label>
              </>
            )}
            <button
              disabled={busy}
              type="submit"
              className="mt-6 w-full rounded-xl bg-primary p-3 text-label-md text-on-primary transition-colors hover:bg-primary-container disabled:opacity-60"
            >
              {busy ? (registering ? 'Đang đăng ký...' : 'Đang đăng nhập...') : (registering ? 'Đăng ký' : 'Đăng nhập')}
            </button>

            <p className="mt-4 text-center text-body-sm text-on-surface-variant">
              {registering ? 'Đã có tài khoản? ' : 'Chưa có tài khoản? '}
              <button type="button" disabled={busy} onClick={() => { setRegistering(!registering); setError(''); setSuccess(''); setPassword(''); setConfirmPassword(''); }} className="text-primary underline disabled:opacity-60">
                {registering ? 'Đăng nhập' : 'Đăng ký'}
              </button>
            </p>

            <div className="relative my-6 flex items-center justify-center">
              <div className="absolute inset-0 flex items-center">
                <div className="w-full border-t border-surface-container" />
              </div>
              <span className="relative bg-surface-container-lowest px-3 text-label-sm text-on-surface-variant">hoặc</span>
            </div>

            <GoogleAction mode="login" />
          </form>
        )}
      </section>
    </div>
  );
}
