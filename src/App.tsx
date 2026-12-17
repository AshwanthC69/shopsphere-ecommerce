import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  ArrowRight,
  Check,
  ChevronDown,
  Heart,
  Menu,
  Minus,
  Plus,
  Search,
  ShoppingBag,
  Sparkles,
  Star,
  Truck,
  UserRound,
  X,
  Zap,
} from 'lucide-react';
import { fetchCatalog, type CatalogProduct } from './lib/api';
import CustomerPortal from './CustomerPortal';

type Category = string;
type Product = CatalogProduct & { tag?: string };
type CartItem = Product & { quantity: number };

const images = {
  hero: '/images/hero.png',
  placeholder: '/images/products/product-placeholder.svg',
};

const categoryTones: Record<string, string> = {
  'books-stationery': 'category-books',
  'beauty-personal-care': 'category-beauty',
  'fitness-wellness': 'category-fitness',
  electronics: 'category-tech',
  'fashion-accessories': 'category-fashion',
  'home-living': 'category-home',
};

const formatPrice = (price: number) => `₹${price.toLocaleString('en-IN')}`;

function App() {
  const [products, setProducts] = useState<Product[]>([]);
  const [catalogStatus, setCatalogStatus] = useState<'loading' | 'ready' | 'error'>('loading');
  const [catalogError, setCatalogError] = useState('');
  const [catalogAttempt, setCatalogAttempt] = useState(0);
  const [activeCategory, setActiveCategory] = useState<Category>('All');
  const [search, setSearch] = useState('');
  const [sort, setSort] = useState('featured');
  const [wishlist, setWishlist] = useState<string[]>(() => {
    try {
      const savedWishlist: unknown = JSON.parse(localStorage.getItem('shopsphere-wishlist') ?? '[]');
      return Array.isArray(savedWishlist)
        ? savedWishlist.filter((productId): productId is string => typeof productId === 'string')
        : [];
    } catch {
      return [];
    }
  });
  const [cart, setCart] = useState<CartItem[]>(() => {
    try {
      const savedCart = localStorage.getItem('shopsphere-cart');
      return savedCart ? JSON.parse(savedCart) as CartItem[] : [];
    } catch {
      return [];
    }
  });
  const [cartOpen, setCartOpen] = useState(false);
  const [portalView, setPortalView] = useState<'account' | 'checkout' | null>(null);
  const [customerEmail, setCustomerEmail] = useState<string | null>(null);
  const [selectedProduct, setSelectedProduct] = useState<Product | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const [notice, setNotice] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    setCatalogStatus('loading');
    setCatalogError('');
    fetchCatalog(controller.signal)
      .then((catalog) => {
        setProducts(catalog.map((product) => ({
          ...product,
          tag: product.isFeatured ? 'Featured' : undefined,
        })));
        setCatalogStatus('ready');
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setCatalogError(error instanceof Error ? error.message : 'The product catalog could not be loaded.');
        setCatalogStatus('error');
      });
    return () => controller.abort();
  }, [catalogAttempt]);

  const categories = useMemo(() => {
    const counts = new Map<string, { slug: string; count: number }>();
    products.forEach((product) => {
      const current = counts.get(product.category);
      counts.set(product.category, {
        slug: product.categorySlug,
        count: (current?.count ?? 0) + 1,
      });
    });
    return [...counts.entries()].map(([name, details]) => ({
      name,
      count: `${String(details.count).padStart(2, '0')} products`,
      tone: categoryTones[details.slug] ?? 'category-home',
    }));
  }, [products]);

  const filteredProducts = useMemo(() => {
    const result = products.filter((product) => {
      const categoryMatch = activeCategory === 'All' || product.category === activeCategory;
      const searchMatch = `${product.name} ${product.category} ${product.description}`.toLowerCase().includes(search.toLowerCase());
      return categoryMatch && searchMatch;
    });
    return [...result].sort((a, b) => {
      if (sort === 'price-low') return a.price - b.price;
      if (sort === 'price-high') return b.price - a.price;
      if (sort === 'rating') return b.rating - a.rating;
      return Number(b.isFeatured) - Number(a.isFeatured);
    });
  }, [activeCategory, products, search, sort]);

  useEffect(() => {
    localStorage.setItem('shopsphere-cart', JSON.stringify(cart));
  }, [cart]);

  useEffect(() => {
    localStorage.setItem('shopsphere-wishlist', JSON.stringify(wishlist));
  }, [wishlist]);

  const cartCount = cart.reduce((sum, item) => sum + item.quantity, 0);
  const subtotal = cart.reduce((sum, item) => sum + item.price * item.quantity, 0);
  const shipping = subtotal > 2500 || subtotal === 0 ? 0 : 149;

  const addToCart = (product: Product) => {
    setCart((current) => {
      const existing = current.find((item) => item.id === product.id);
      return existing ? current.map((item) => item.id === product.id ? { ...item, quantity: item.quantity + 1 } : item) : [...current, { ...product, quantity: 1 }];
    });
    setNotice(`${product.name} added to your bag`);
    setTimeout(() => setNotice(''), 2600);
  };

  const updateQuantity = (id: string | number, amount: number) => setCart((current) => current.flatMap((item) => item.id === id ? (item.quantity + amount > 0 ? [{ ...item, quantity: item.quantity + amount }] : []) : [item]));

  const scrollToShop = () => document.getElementById('shop')?.scrollIntoView({ behavior: 'smooth' });
  const handleCustomerChange = useCallback((email: string | null) => setCustomerEmail(email), []);
  const handleOrderPlaced = useCallback(() => setCart([]), []);

  return (
    <div className="app-shell">
      {notice && <div className="toast"><Check size={16} /> {notice}</div>}
      <div className="announcement"><span>Free shipping on orders over ₹2,500</span><span className="announcement-detail">Thoughtful goods for everyday living <span>·</span> New season, now open</span><span>Explore the journal <ArrowRight size={13} /></span></div>
      <header className="site-header">
        <button className="mobile-menu" onClick={() => setMenuOpen(!menuOpen)} aria-label="Open menu"><Menu size={22} /></button>
        <a className="brand" href="#top"><span className="brand-mark"><Sparkles size={17} /></span><span>Shop<span>Sphere</span></span></a>
        <nav className={menuOpen ? 'main-nav menu-open' : 'main-nav'}>
          <a href="#shop" onClick={() => setMenuOpen(false)}>Shop</a>
          <a href="#categories" onClick={() => setMenuOpen(false)}>Collections</a>
          <a href="#about" onClick={() => setMenuOpen(false)}>Our story</a>
          <a href="#journal" onClick={() => setMenuOpen(false)}>Journal</a>
          <button className="account-menu-link" onClick={() => { setMenuOpen(false); setPortalView('account'); }}>{customerEmail ? 'My account' : 'Sign in'}</button>
        </nav>
        <div className="header-actions">
          <button className="icon-button" aria-label="Search" onClick={scrollToShop}><Search size={19} /></button>
          <button className="icon-button account-button" aria-label={customerEmail ? `Account signed in as ${customerEmail}` : 'Sign in or create an account'} title={customerEmail ?? 'Account'} onClick={() => setPortalView('account')}><UserRound size={19} /></button>
          <button className="bag-button" onClick={() => setCartOpen(true)}><ShoppingBag size={19} /><span>Bag</span><b>{cartCount}</b></button>
        </div>
      </header>

      <main id="top">
        <section className="hero-section">
          <div className="hero-copy">
            <p className="eyebrow"><span className="eyebrow-line" /> Curated for the considered life</p>
            <h1>Discover everyday <em>essentials.</em></h1>
            <p className="hero-description">Objects with purpose, made to be lived with. Explore a thoughtful collection of things that bring a little more ease and beauty to the everyday.</p>
            <div className="hero-actions"><button className="primary-button" onClick={scrollToShop}>Shop the collection <ArrowRight size={17} /></button><a className="text-link" href="#about">Why ShopSphere <ArrowRight size={15} /></a></div>
            <div className="hero-proof"><div className="avatar-stack"><span>AS</span><span>MK</span><span>RP</span></div><span>Loved by <strong>12,000+</strong> thoughtful shoppers</span></div>
          </div>
          <div className="hero-visual"><img src={images.hero} alt="A considered collection of everyday essentials" /><div className="hero-float-card"><span className="float-icon"><Zap size={15} /></span><div><strong>New season</strong><small>Curated for now</small></div></div><div className="hero-stamp">Good things<br /><span>take time</span></div></div>
        </section>

        <section className="service-strip"><div><Truck size={20} /><span><strong>Free shipping</strong><small>On orders over ₹2,500</small></span></div><div><Check size={20} /><span><strong>Thoughtfully chosen</strong><small>Quality over quantity</small></span></div><div><Heart size={20} /><span><strong>Made to last</strong><small>Goods with a longer life</small></span></div><div><Star size={20} /><span><strong>4.9/5 rating</strong><small>From our community</small></span></div></section>

        <section className="section categories-section" id="categories"><div className="section-heading"><div><p className="eyebrow">Browse by feeling</p><h2>Find your <em>everyday.</em></h2></div><button className="text-link" onClick={scrollToShop}>View all categories <ArrowRight size={15} /></button></div><div className="category-grid">{catalogStatus === 'loading' && <p className="catalog-message">Loading collections…</p>}{catalogStatus === 'error' && <p className="catalog-message">Collections are unavailable until the catalog loads.</p>}{catalogStatus === 'ready' && categories.map((category, index) => <button key={category.name} className={`category-card ${category.tone}`} onClick={() => { setActiveCategory(category.name); scrollToShop(); }}><span className="category-number">0{index + 1}</span><div><h3>{category.name}</h3><p>{category.count}</p></div><span className="category-arrow"><ArrowRight size={17} /></span></button>)}</div></section>

        <section className="section shop-section" id="shop"><div className="section-heading shop-heading"><div><p className="eyebrow">The collection</p><h2>Small things, <em>well chosen.</em></h2><p className="section-note">A considered edit of products for your home, body, mind, and the spaces in between.</p></div><span className="product-count">{catalogStatus === 'loading' ? 'Loading…' : `${filteredProducts.length} products`}</span></div><div className="shop-controls"><div className="filter-pills"><button className={activeCategory === 'All' ? 'active' : ''} onClick={() => setActiveCategory('All')}>All</button>{categories.map((category) => <button key={category.name} className={activeCategory === category.name ? 'active' : ''} onClick={() => setActiveCategory(category.name)}>{category.name}</button>)}</div><label className="sort-select"><span>Sort by</span><select value={sort} onChange={(event) => setSort(event.target.value)}><option value="featured">Featured</option><option value="price-low">Price: Low to high</option><option value="price-high">Price: High to low</option><option value="rating">Top rated</option></select><ChevronDown size={15} /></label></div><div className="search-field"><Search size={18} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search the collection..." />{search && <button onClick={() => setSearch('')}><X size={16} /></button>}</div><div className="product-grid">{catalogStatus === 'loading' && <p className="catalog-message" role="status">Loading products…</p>}{catalogStatus === 'error' && <div className="catalog-message" role="alert"><span>{catalogError}</span><button className="text-link" onClick={() => setCatalogAttempt((attempt) => attempt + 1)}>Try again</button></div>}{catalogStatus === 'ready' && filteredProducts.length === 0 && <p className="catalog-message">No products match your search. Try another search or category.</p>}{catalogStatus === 'ready' && filteredProducts.map((product) => <article className="product-card" key={product.id}><div className="product-image-wrap" onClick={() => setSelectedProduct(product)}><img src={product.image || images.placeholder} alt={product.name} onError={(event) => { event.currentTarget.src = images.placeholder; }} /><div className="product-overlay"><span>Quick view</span><ArrowRight size={15} /></div>{product.tag && <span className="product-tag">{product.tag}</span>}<button className="wish-button" aria-label={`${wishlist.includes(product.id) ? 'Remove' : 'Add'} ${product.name} ${wishlist.includes(product.id) ? 'from' : 'to'} wishlist`} aria-pressed={wishlist.includes(product.id)} onClick={(event) => { event.stopPropagation(); setWishlist((current) => current.includes(product.id) ? current.filter((id) => id !== product.id) : [...current, product.id]); }}><Heart size={17} fill={wishlist.includes(product.id) ? 'currentColor' : 'none'} style={{ color: wishlist.includes(product.id) ? '#d5483f' : undefined }} /></button></div><div className="product-info"><div><p className="product-category">{product.category}</p><h3>{product.name}</h3></div><span className="product-price">{formatPrice(product.price)}</span></div><div className="product-bottom"><span className="rating"><Star size={13} fill="currentColor" /> {product.rating}</span><button className="add-button" disabled={!product.stockAvailable} onClick={() => addToCart(product)}>{product.stockAvailable ? 'Add to bag' : 'Out of stock'} {product.stockAvailable && <Plus size={15} />}</button></div></article>)}</div></section>

        <section className="feature-banner" id="about"><div className="feature-content"><p className="eyebrow">The ShopSphere edit</p><h2>Better choices,<br /><em>beautifully simple.</em></h2><p>We believe the things around us shape how we feel. So we choose pieces that are useful, enduring, and quietly lovely — giving you fewer things to love more.</p><button className="light-button">Read our story <ArrowRight size={16} /></button></div><div className="feature-list"><div><span>01</span><p><strong>Considered</strong><br />Every piece earns its place.</p></div><div><span>02</span><p><strong>Honest</strong><br />Good materials, clear prices.</p></div><div><span>03</span><p><strong>Enduring</strong><br />Made for more than one season.</p></div></div></section>

        <section className="section testimonial-section"><p className="eyebrow centered">From the community</p><h2 className="centered-heading">“The kind of store that makes<br /><em>everyday feel special.”</em></h2><div className="testimonial-meta"><div className="avatar">PD</div><div><strong>Priya D.</strong><span>Verified customer · Mumbai</span></div><div className="stars"><Star size={14} fill="currentColor" /><Star size={14} fill="currentColor" /><Star size={14} fill="currentColor" /><Star size={14} fill="currentColor" /><Star size={14} fill="currentColor" /></div></div></section>
        <section className="newsletter-section" id="journal"><div><p className="eyebrow">A note from us</p><h2>Good things, <em>in your inbox.</em></h2><p>A little inspiration, new arrivals, and stories about living with less — but better.</p></div><form onSubmit={(event) => { event.preventDefault(); setNotice('You are on the list. Welcome to ShopSphere.'); }}><input type="email" required placeholder="Your email address" aria-label="Your email address" /><button type="submit">Subscribe <ArrowRight size={16} /></button></form></section>
      </main>

      <footer className="site-footer"><div className="footer-main"><div className="footer-brand"><a className="brand" href="#top"><span className="brand-mark"><Sparkles size={17} /></span><span>Shop<span>Sphere</span></span></a><p>Thoughtful goods for<br />everyday living.</p></div><div className="footer-links"><div><strong>Explore</strong><a href="#shop">Shop all</a><a href="#categories">Collections</a><a href="#about">Our story</a></div><div><strong>Help</strong><a href="#top">Shipping & returns</a><a href="#top">Contact us</a><a href="#top">FAQ</a></div><div><strong>Follow along</strong><a href="#top">Instagram</a><a href="#top">Pinterest</a><a href="#top">Journal</a></div></div></div><div className="footer-bottom"><span>© 2025 ShopSphere. Made for everyday.</span><span>India · INR ₹</span><span>Privacy &nbsp; Terms</span></div></footer>

      {selectedProduct && <div className="modal-backdrop" onClick={() => setSelectedProduct(null)}><div className="product-modal" onClick={(event) => event.stopPropagation()}><button className="modal-close" onClick={() => setSelectedProduct(null)}><X size={19} /></button><img src={selectedProduct.image || images.placeholder} alt={selectedProduct.name} onError={(event) => { event.currentTarget.src = images.placeholder; }} /><div className="modal-copy"><p className="product-category">{selectedProduct.category}</p><h2>{selectedProduct.name}</h2><div className="modal-rating"><span className="rating"><Star size={14} fill="currentColor" /> {selectedProduct.rating}</span><span>{selectedProduct.stockAvailable ? 'In stock · Ships in 2–4 days' : 'Currently unavailable'}</span></div><p>{selectedProduct.description}</p><strong className="modal-price">{formatPrice(selectedProduct.price)}</strong><button className="primary-button full-button" disabled={!selectedProduct.stockAvailable} onClick={() => { addToCart(selectedProduct); setSelectedProduct(null); setCartOpen(true); }}>{selectedProduct.stockAvailable ? 'Add to bag' : 'Out of stock'} {selectedProduct.stockAvailable && <ShoppingBag size={17} />}</button></div></div></div>}
      {cartOpen && <div className="drawer-backdrop" onClick={() => setCartOpen(false)}><aside className="cart-drawer" onClick={(event) => event.stopPropagation()}><div className="drawer-head"><div><p className="eyebrow">Your selection</p><h2>Your bag <span>({cartCount})</span></h2></div><button className="modal-close" onClick={() => setCartOpen(false)}><X size={19} /></button></div>{cart.length === 0 ? <div className="empty-cart"><ShoppingBag size={30} /><h3>Your bag is waiting</h3><p>Find something lovely for your everyday.</p><button className="primary-button" onClick={() => { setCartOpen(false); scrollToShop(); }}>Explore the collection</button></div> : <><div className="cart-items">{cart.map((item) => <div className="cart-item" key={item.id}><img src={item.image} alt={item.name} /><div><p className="product-category">{item.category}</p><h3>{item.name}</h3><strong>{formatPrice(item.price)}</strong><div className="quantity"><button onClick={() => updateQuantity(item.id, -1)}><Minus size={13} /></button><span>{item.quantity}</span><button onClick={() => updateQuantity(item.id, 1)}><Plus size={13} /></button></div></div></div>)}</div><div className="cart-summary"><div><span>Subtotal</span><strong>{formatPrice(subtotal)}</strong></div><div><span>Shipping</span><strong>{shipping === 0 ? 'Free' : formatPrice(shipping)}</strong></div><div className="summary-total"><span>Total</span><strong>{formatPrice(subtotal + shipping)}</strong></div><button className="primary-button full-button" onClick={() => { setCartOpen(false); setPortalView('checkout'); }}>Continue to checkout <ArrowRight size={16} /></button><p className="secure-note"><Check size={14} /> Secure checkout · Demo mode</p></div></>}</aside></div>}
      <CustomerPortal
        view={portalView}
        cart={cart.map(({ id, quantity }) => ({ id, quantity }))}
        onClose={() => setPortalView(null)}
        onOrderPlaced={handleOrderPlaced}
        onCustomerChange={handleCustomerChange}
      />
    </div>
  );
}

export default App;
