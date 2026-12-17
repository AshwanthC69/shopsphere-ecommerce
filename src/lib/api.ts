export interface CatalogProduct {
  id: string;
  name: string;
  description: string;
  price: number;
  rating: number;
  isFeatured: boolean;
  stockAvailable: boolean;
  category: string;
  categorySlug: string;
  image: string;
}

interface ProductPage {
  items: Array<{
    id: string;
    name: string;
    description: string;
    price_paise: number;
    image_path: string;
    rating: number;
    is_featured: boolean;
    stock_available: boolean;
    category: { id: string; name: string; slug: string };
  }>;
  total: number;
  limit: number;
  offset: number;
}

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/+$/, '');
const PAGE_SIZE = 100;

export interface CustomerProfile {
  full_name: string;
  phone: string | null;
}

export interface CheckoutAddress {
  full_name: string;
  phone: string;
  address_line1: string;
  city: string;
  state: string;
  postal_code: string;
  country: string;
}

export interface CustomerOrder {
  id: string;
  status: string;
  subtotal_paise: number;
  shipping_paise: number;
  total_paise: number;
  payment_status: string;
  created_at: string;
  shipping_address: CheckoutAddress;
  items: Array<{ product_id: string | null; product_name: string; unit_price_paise: number; quantity: number }>;
}

async function customerRequest<T>(path: string, accessToken: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      Accept: 'application/json',
      Authorization: `Bearer ${accessToken}`,
      ...(init.body ? { 'Content-Type': 'application/json' } : {}),
      ...init.headers,
    },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null) as { detail?: unknown } | null;
    const detail = typeof body?.detail === 'string' ? body.detail : 'The request could not be completed.';
    throw new Error(detail);
  }
  return response.json() as Promise<T>;
}

export function fetchCustomerProfile(accessToken: string): Promise<CustomerProfile> {
  return customerRequest('/profile', accessToken);
}

export function saveCustomerProfile(accessToken: string, profile: CustomerProfile): Promise<CustomerProfile> {
  return customerRequest('/profile', accessToken, { method: 'PUT', body: JSON.stringify(profile) });
}

export async function fetchCustomerOrders(accessToken: string): Promise<CustomerOrder[]> {
  const orders: unknown = await customerRequest('/orders', accessToken);
  if (!Array.isArray(orders)) {
    throw new Error('Order history returned an invalid response. Please try again.');
  }
  return orders as CustomerOrder[];
}

export function placeCustomerOrder(
  accessToken: string,
  idempotencyKey: string,
  items: Array<{ product_id: string; quantity: number }>,
  shippingAddress: CheckoutAddress,
): Promise<CustomerOrder> {
  return customerRequest('/orders', accessToken, {
    method: 'POST',
    headers: { 'Idempotency-Key': idempotencyKey },
    body: JSON.stringify({ items, shipping_address: shippingAddress }),
  });
}

function resolveImagePath(imagePath: string): string {
  if (!imagePath.trim()) return '/images/products/product-placeholder.svg';
  if (/^https?:\/\//i.test(imagePath)) return imagePath;
  return `/${imagePath.replace(/^\/+/, '')}`;
}

export async function fetchCatalog(signal?: AbortSignal): Promise<CatalogProduct[]> {
  const rows: ProductPage['items'] = [];
  let offset = 0;
  let total = Number.POSITIVE_INFINITY;

  while (offset < total) {
    const query = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String(offset) });
    const response = await fetch(`${API_BASE_URL}/api/products?${query}`, {
      headers: { Accept: 'application/json' },
      signal,
    });

    if (!response.ok) {
      throw new Error('The product catalog is temporarily unavailable. Please try again.');
    }

    const page = await response.json() as ProductPage;
    if (!Array.isArray(page.items) || !Number.isInteger(page.total)) {
      throw new Error('The product catalog returned an invalid response.');
    }

    rows.push(...page.items);
    if (page.items.length === 0) break;
    offset += page.items.length;
    total = page.total;
  }

  return rows.map((product) => ({
    id: product.id,
    name: product.name,
    description: product.description,
    price: product.price_paise / 100,
    rating: product.rating,
    isFeatured: product.is_featured,
    stockAvailable: product.stock_available,
    category: product.category.name,
    categorySlug: product.category.slug,
    image: resolveImagePath(product.image_path),
  }));
}
