import { useEffect, useRef, useState, type FormEvent } from 'react';
import type { Session } from '@supabase/supabase-js';
import { Check, LockKeyhole, LogOut, X } from 'lucide-react';
import {
  fetchCustomerOrders,
  fetchCustomerProfile,
  placeCustomerOrder,
  saveCustomerProfile,
  type CheckoutAddress,
  type CustomerOrder,
  type CustomerProfile,
} from './lib/api';
import { supabase } from './lib/supabase';
import './customer.css';

interface CheckoutItem {
  id: string;
  quantity: number;
}

interface CustomerPortalProps {
  view: 'account' | 'checkout' | null;
  cart: CheckoutItem[];
  onClose: () => void;
  onOrderPlaced: () => void;
  onCustomerChange: (email: string | null) => void;
}

const emptyProfile: CustomerProfile = { full_name: '', phone: '' };
const emptyAddress: CheckoutAddress = {
  full_name: '',
  phone: '',
  address_line1: '',
  city: '',
  state: '',
  postal_code: '',
  country: 'India',
};
const formatPrice = (paise: number) => `₹${(paise / 100).toLocaleString('en-IN')}`;

export default function CustomerPortal({
  view,
  cart,
  onClose,
  onOrderPlaced,
  onCustomerChange,
}: CustomerPortalProps) {
  const [session, setSession] = useState<Session | null>(null);
  const [authMode, setAuthMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [authBusy, setAuthBusy] = useState(false);
  const [profile, setProfile] = useState<CustomerProfile>(emptyProfile);
  const [orders, setOrders] = useState<CustomerOrder[]>([]);
  const [ordersError, setOrdersError] = useState('');
  const [profileBusy, setProfileBusy] = useState(false);
  const [ordersBusy, setOrdersBusy] = useState(false);
  const [checkoutAddress, setCheckoutAddress] = useState<CheckoutAddress>(emptyAddress);
  const [checkoutBusy, setCheckoutBusy] = useState(false);
  const [authMessage, setAuthMessage] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [confirmation, setConfirmation] = useState<CustomerOrder | null>(null);
  const idempotencyKey = useRef<string | null>(null);
  const cartSignature = cart.map(({ id, quantity }) => `${id}:${quantity}`).join('|');

  useEffect(() => {
    idempotencyKey.current = null;
  }, [cartSignature]);

  useEffect(() => {
    if (!supabase) return;
    void supabase.auth.getSession().then(({ data }) => setSession(data.session));
    const { data: { subscription } } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      setSession(nextSession);
    });
    return () => subscription.unsubscribe();
  }, []);

  useEffect(() => {
    onCustomerChange(session?.user.email ?? null);
  }, [onCustomerChange, session]);

  useEffect(() => {
    if (!session || !view) return;
    let active = true;
    setError('');
    setProfileBusy(true);
    void fetchCustomerProfile(session.access_token)
      .then((customerProfile) => {
        if (!active) return;
        setProfile(customerProfile);
        setCheckoutAddress((current) => ({
          ...current,
          full_name: current.full_name || customerProfile.full_name,
          phone: current.phone || customerProfile.phone || '',
        }));
      })
      .catch((requestError: unknown) => {
        if (active) setError(requestError instanceof Error ? requestError.message : 'Profile could not be loaded.');
      })
      .finally(() => { if (active) setProfileBusy(false); });

    if (view === 'account') {
      setOrdersError('');
      setOrdersBusy(true);
      void fetchCustomerOrders(session.access_token)
        .then((customerOrders) => {
          if (!active) return;
          setOrders(customerOrders);
          setOrdersError('');
        })
        .catch((requestError: unknown) => {
          if (active) setOrdersError(requestError instanceof Error ? requestError.message : 'Order history could not be loaded.');
        })
        .finally(() => { if (active) setOrdersBusy(false); });
    }
    return () => { active = false; };
  }, [session, view]);

  const submitAuth = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError('');
    setAuthMessage('');
    if (!supabase) {
      setError('Customer authentication is not configured.');
      return;
    }
    setAuthBusy(true);
    try {
      if (authMode === 'register') {
        const { data, error: authError } = await supabase.auth.signUp({ email, password });
        if (authError) throw authError;
        if (!data.session) {
          setAuthMessage('Check your email to confirm your account, then sign in.');
        } else {
          setAuthMessage('Your ShopSphere account is ready.');
        }
      } else {
        const { error: authError } = await supabase.auth.signInWithPassword({ email, password });
        if (authError) throw authError;
        setPassword('');
        setAuthMessage('You are signed in.');
      }
    } catch (authError) {
      setError(authError instanceof Error ? authError.message : 'Authentication could not be completed.');
    } finally {
      setAuthBusy(false);
    }
  };

  const signOut = async () => {
    if (!supabase) return;
    const { error: authError } = await supabase.auth.signOut();
    if (authError) setError('Sign out could not be completed. Please try again.');
    else {
      setProfile(emptyProfile);
      setOrders([]);
      setNotice('You have been signed out.');
    }
  };

  const submitProfile = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!session) return;
    setError('');
    setProfileBusy(true);
    try {
      const saved = await saveCustomerProfile(session.access_token, {
        full_name: profile.full_name.trim(),
        phone: profile.phone?.trim() ?? '',
      });
      setProfile(saved);
      setNotice('Your profile has been saved.');
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Profile could not be saved.');
    } finally {
      setProfileBusy(false);
    }
  };

  const updateCheckoutAddress = (field: keyof CheckoutAddress, value: string) => {
    idempotencyKey.current = null;
    setCheckoutAddress((current) => ({ ...current, [field]: value }));
  };

  const submitCheckout = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!session) return;
    setError('');
    setCheckoutBusy(true);
    try {
      const normalizedAddress = {
        ...checkoutAddress,
        full_name: checkoutAddress.full_name.trim(),
        phone: checkoutAddress.phone.trim(),
        address_line1: checkoutAddress.address_line1.trim(),
        city: checkoutAddress.city.trim(),
        state: checkoutAddress.state.trim(),
        postal_code: checkoutAddress.postal_code.trim(),
      };
      await saveCustomerProfile(session.access_token, {
        full_name: normalizedAddress.full_name,
        phone: normalizedAddress.phone,
      });
      const createdOrder = await placeCustomerOrder(
        session.access_token,
        idempotencyKey.current ?? (idempotencyKey.current = crypto.randomUUID()),
        cart.map(({ id, quantity }) => ({ product_id: id, quantity })),
        normalizedAddress,
      );
      setConfirmation(createdOrder);
      setOrders((current) => [createdOrder, ...current]);
      idempotencyKey.current = null;
      onOrderPlaced();
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Checkout could not be completed.');
    } finally {
      setCheckoutBusy(false);
    }
  };

  if (!view) return null;

  const renderAuth = () => (
    <>
      <p className="eyebrow">Your ShopSphere account</p>
      <h2 id="customer-panel-title">{view === 'checkout' ? 'Sign in to checkout' : authMode === 'login' ? 'Welcome back.' : 'Create your account.'}</h2>
      <p className="customer-intro">{view === 'checkout' ? 'Sign in or create an account to place your order securely.' : 'Save your details and keep your orders close.'}</p>
      {!supabase && <p className="customer-error">Configure the public Supabase URL and anon key in the frontend environment to enable sign in.</p>}
      <form className="customer-form" onSubmit={submitAuth}>
        <label>Email address<input type="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} /></label>
        <label>Password<input type="password" autoComplete={authMode === 'login' ? 'current-password' : 'new-password'} minLength={8} required value={password} onChange={(event) => setPassword(event.target.value)} /></label>
        <button className="primary-button full-button" type="submit" disabled={authBusy || !supabase}>
          {authBusy ? 'Please wait…' : authMode === 'login' ? 'Sign in' : 'Create account'}
        </button>
      </form>
      {authMessage && <p className="customer-notice" role="status">{authMessage}</p>}
      <button className="customer-switch" type="button" onClick={() => { setAuthMode(authMode === 'login' ? 'register' : 'login'); setError(''); setAuthMessage(''); }}>
        {authMode === 'login' ? 'New to ShopSphere? Create an account' : 'Already have an account? Sign in'}
      </button>
    </>
  );

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <section className="customer-panel" role="dialog" aria-modal="true" aria-labelledby="customer-panel-title" onClick={(event) => event.stopPropagation()}>
        <button className="modal-close" type="button" aria-label="Close" onClick={onClose}><X size={19} /></button>
        {confirmation ? (
          <>
            <p className="eyebrow">Order confirmed</p>
            <h2 id="customer-panel-title">Thank you for your order.</h2>
            <p className="customer-intro">Order #{confirmation.id.slice(0, 8)} has been placed. Payment remains in demo mode; no payment was collected.</p>
            <div className="customer-order-total"><span>Order total</span><strong>{formatPrice(confirmation.total_paise)}</strong></div>
            <p className="customer-order-status">Status: {confirmation.status} · Payment: {confirmation.payment_status}</p>
            <button className="primary-button full-button" type="button" onClick={onClose}>Continue shopping <Check size={16} /></button>
          </>
        ) : !session ? (
          renderAuth()
        ) : view === 'checkout' ? (
          <>
            <p className="eyebrow">Secure checkout</p>
            <h2 id="customer-panel-title">Delivery details.</h2>
            <p className="customer-intro"><LockKeyhole size={14} /> Signed in as {session.user.email}. Payment is not collected in demo mode.</p>
            <form className="customer-form customer-checkout-form" onSubmit={submitCheckout}>
              <label>Full name<input autoComplete="name" required maxLength={100} value={checkoutAddress.full_name} onChange={(event) => updateCheckoutAddress('full_name', event.target.value)} /></label>
              <label>Phone number<input autoComplete="tel" type="tel" required minLength={7} maxLength={30} value={checkoutAddress.phone} onChange={(event) => updateCheckoutAddress('phone', event.target.value)} /></label>
              <label className="customer-wide">Address<input autoComplete="street-address" required maxLength={200} value={checkoutAddress.address_line1} onChange={(event) => updateCheckoutAddress('address_line1', event.target.value)} /></label>
              <label>City<input autoComplete="address-level2" required maxLength={100} value={checkoutAddress.city} onChange={(event) => updateCheckoutAddress('city', event.target.value)} /></label>
              <label>State<input autoComplete="address-level1" required maxLength={100} value={checkoutAddress.state} onChange={(event) => updateCheckoutAddress('state', event.target.value)} /></label>
              <label>PIN code<input autoComplete="postal-code" inputMode="numeric" pattern="[0-9]{6}" required minLength={6} maxLength={6} value={checkoutAddress.postal_code} onChange={(event) => updateCheckoutAddress('postal_code', event.target.value)} /></label>
              <button className="primary-button full-button customer-wide" type="submit" disabled={checkoutBusy || cart.length === 0}>
                {checkoutBusy ? 'Placing order…' : 'Place demo order'}
              </button>
            </form>
          </>
        ) : (
          <>
            <p className="eyebrow">Your account</p>
            <h2 id="customer-panel-title">Good to see you.</h2>
            <div className="customer-signed-in"><span>Signed in as <strong>{session.user.email}</strong></span><button type="button" onClick={() => void signOut()}><LogOut size={14} /> Sign out</button></div>
            <form className="customer-form customer-profile-form" onSubmit={submitProfile}>
              <label>Full name<input autoComplete="name" required maxLength={100} value={profile.full_name} onChange={(event) => setProfile((current) => ({ ...current, full_name: event.target.value }))} /></label>
              <label>Phone number<input autoComplete="tel" type="tel" required minLength={7} maxLength={30} value={profile.phone ?? ''} onChange={(event) => setProfile((current) => ({ ...current, phone: event.target.value }))} /></label>
              <button className="primary-button full-button" type="submit" disabled={profileBusy}>{profileBusy ? 'Saving…' : 'Save profile'}</button>
            </form>
            <div className="customer-history">
              <h3>Order history</h3>
              {ordersBusy ? <p>Loading your orders…</p> : ordersError ? <p className="customer-error" role="alert">{ordersError}</p> : orders.length === 0 ? <p>You haven’t placed any orders yet.</p> : orders.map((order) => (
                <article className="customer-order" key={order.id}>
                  <div><strong>Order #{order.id.slice(0, 8)}</strong><span>{new Date(order.created_at).toLocaleDateString()}</span></div>
                  <div><span>{order.status} · {order.items.length} item{order.items.length === 1 ? '' : 's'}</span><strong>{formatPrice(order.total_paise)}</strong></div>
                </article>
              ))}
            </div>
          </>
        )}
        {error && <p className="customer-error" role="alert">{error}</p>}
        {notice && <p className="customer-notice" role="status">{notice}</p>}
      </section>
    </div>
  );
}
