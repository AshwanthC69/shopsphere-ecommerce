import { useEffect, useMemo, useState } from 'react';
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

type Category = 'All' | 'Books & Stationery' | 'Beauty & Personal Care' | 'Fitness & Wellness' | 'Electronics' | 'Fashion & Accessories' | 'Home & Living';
type Product = { id: number; name: string; category: Exclude<Category, 'All'>; price: number; rating: number; tag?: string; image: string; description: string };
type CartItem = Product & { quantity: number };

const images = {
  hero: '/images/hero.png',
  placeholder: '/images/products/product-placeholder.svg',
};

const productImageFiles: Record<string, string> = {
  'linen-notebook-set': '/images/products/linen-notebook-set.png',
  'kitchen-atlas-cookbook': '/images/products/kitchen-atlas-cookbook.png',
  'the-quiet-algorithm': '/images/products/the-quiet-algorithm.png',
  'bamboo-skincare-kit': '/images/products/bamboo-skincare-kit.png',
  'cedar-sage-candle': '/images/products/cedar-sage-candle.png',
  'velvet-lip-tint-set': '/images/products/velvet-lip-tint-set.png',
  'dew-hydrating-serum': '/images/products/dew-hydrating-serum.png',
  'ironcore-dumbbell-pair': '/images/products/ironcore-dumbbell-pair.png',
  'summit-insulated-bottle': '/images/products/summit-insulated-bottle.png',
  'flow-yoga-mat': '/images/products/flow-yoga-mat.png',
  'stride-running-shoes': '/images/products/stride-running-shoes.png',
  'aurora-wireless-headphones': '/images/products/aurora-wireless-headphones.png',
  'voltedge-power-bank': '/images/products/voltedge-power-bank.png',
  'nimbus-bluetooth-speaker': '/images/products/nimbus-bluetooth-speaker.png',
  'pulse-smartwatch': '/images/products/pulse-smartwatch.png',
  'everyday-leather-sneakers': '/images/products/everyday-leather-sneakers.png',
  'harbor-denim-jacket': '/images/products/harbor-denim-jacket.png',
  'solstice-sunglasses': '/images/products/solstice-sunglasses.png',
  'meridian-canvas-backpack': '/images/products/meridian-canvas-backpack.png',
  'terra-planter-trio': '/images/products/terra-planter-trio.png',
  'arc-desk-lamp': '/images/products/arc-desk-lamp.png',
  'linen-throw-blanket': '/images/products/linen-throw-blanket.png',
  'ember-ceramic-mug-set': '/images/products/ember-ceramic-mug-set.png',
};

const productImage = (fileKey: string) => productImageFiles[fileKey] ?? images.placeholder;

const products: Product[] = [
  { id: 1, name: 'Linen Notebook Set', category: 'Books & Stationery', price: 1299, rating: 4.9, tag: 'Bestseller', image: productImage('linen-notebook-set'), description: 'Three beautifully bound notebooks for thoughts worth keeping.' },
  { id: 2, name: 'Kitchen Atlas Cookbook', category: 'Books & Stationery', price: 1899, rating: 4.8, tag: 'New', image: productImage('kitchen-atlas-cookbook'), description: 'A generous guide to seasonal cooking and gathering around the table.' },
  { id: 3, name: 'The Quiet Algorithm', category: 'Books & Stationery', price: 999, rating: 4.7, image: productImage('the-quiet-algorithm'), description: 'A considered essay on technology, attention, and living well.' },
  { id: 4, name: 'Small Gardens Handbook', category: 'Books & Stationery', price: 1499, rating: 4.8, image: productImage('small-gardens-handbook'), description: 'Thoughtful ideas for growing something lovely in any space.' },
  { id: 5, name: 'Bamboo Skincare Kit', category: 'Beauty & Personal Care', price: 2199, rating: 4.9, tag: 'Bestseller', image: productImage('bamboo-skincare-kit'), description: 'A calm, uncomplicated ritual made with plant-derived ingredients.' },
  { id: 6, name: 'Cedar & Sage Candle', category: 'Beauty & Personal Care', price: 899, rating: 4.6, image: productImage('cedar-sage-candle'), description: 'A warm, grounding scent for slower evenings.' },
  { id: 7, name: 'Velvet Lip Tint Set', category: 'Beauty & Personal Care', price: 1199, rating: 4.7, image: productImage('velvet-lip-tint-set'), description: 'Three soft, buildable shades with a comfortable finish.' },
  { id: 8, name: 'Dew Hydrating Serum', category: 'Beauty & Personal Care', price: 1599, rating: 4.8, tag: 'New', image: productImage('dew-hydrating-serum'), description: 'A light daily layer for skin that feels refreshed and cared for.' },
  { id: 9, name: 'IronCore Dumbbell Pair', category: 'Fitness & Wellness', price: 3299, rating: 4.6, image: productImage('ironcore-dumbbell-pair'), description: 'Compact, considered strength training for a more capable everyday.' },
  { id: 10, name: 'Summit Insulated Bottle', category: 'Fitness & Wellness', price: 1399, rating: 4.9, tag: 'Bestseller', image: productImage('summit-insulated-bottle'), description: 'Cold for hours, easy to carry, and made for the daily ritual.' },
  { id: 11, name: 'Flow Yoga Mat', category: 'Fitness & Wellness', price: 1799, rating: 4.8, image: productImage('flow-yoga-mat'), description: 'A supportive, quietly beautiful foundation for your practice.' },
  { id: 12, name: 'Stride Running Shoes', category: 'Fitness & Wellness', price: 4499, rating: 4.7, image: productImage('stride-running-shoes'), description: 'Responsive comfort for morning miles and new routes.' },
  { id: 13, name: 'Aurora Wireless Headphones', category: 'Electronics', price: 6499, rating: 4.8, tag: 'New', image: productImage('aurora-wireless-headphones'), description: 'Immersive sound with a calm, comfortable silhouette.' },
  { id: 14, name: 'VoltEdge Power Bank', category: 'Electronics', price: 1899, rating: 4.6, image: productImage('voltedge-power-bank'), description: 'Reliable power for commutes, weekends, and the unexpected.' },
  { id: 15, name: 'Nimbus Bluetooth Speaker', category: 'Electronics', price: 2999, rating: 4.7, image: productImage('nimbus-bluetooth-speaker'), description: 'Room-filling sound in a compact, easygoing form.' },
  { id: 16, name: 'Pulse Smartwatch', category: 'Electronics', price: 7999, rating: 4.5, image: productImage('pulse-smartwatch'), description: 'Helpful daily insights without adding noise to your day.' },
  { id: 17, name: 'Everyday Leather Sneakers', category: 'Fashion & Accessories', price: 3899, rating: 4.8, tag: 'Bestseller', image: productImage('everyday-leather-sneakers'), description: 'An easy, polished pair built for all-day movement.' },
  { id: 18, name: 'Harbor Denim Jacket', category: 'Fashion & Accessories', price: 2999, rating: 4.7, image: productImage('harbor-denim-jacket'), description: 'A dependable layer with a softly structured fit.' },
  { id: 19, name: 'Solstice Sunglasses', category: 'Fashion & Accessories', price: 1699, rating: 4.6, image: productImage('solstice-sunglasses'), description: 'A classic frame with a warm, modern point of view.' },
  { id: 20, name: 'Meridian Canvas Backpack', category: 'Fashion & Accessories', price: 2499, rating: 4.9, tag: 'New', image: productImage('meridian-canvas-backpack'), description: 'Room for the essentials, designed to go wherever you do.' },
  { id: 21, name: 'Terra Planter Trio', category: 'Home & Living', price: 1799, rating: 4.8, image: productImage('terra-planter-trio'), description: 'Three tactile planters for a little more green at home.' },
  { id: 22, name: 'Arc Desk Lamp', category: 'Home & Living', price: 2299, rating: 4.7, image: productImage('arc-desk-lamp'), description: 'Warm, focused light for work, reading, and making.' },
  { id: 23, name: 'Linen Throw Blanket', category: 'Home & Living', price: 2699, rating: 4.9, tag: 'Bestseller', image: productImage('linen-throw-blanket'), description: 'An airy layer of comfort for the sofa or the end of the bed.' },
  { id: 24, name: 'Ember Ceramic Mug Set', category: 'Home & Living', price: 1199, rating: 4.8, image: productImage('ember-ceramic-mug-set'), description: 'A pair of hand-feeling mugs for the first cup and the last.' },
];

const categories: { name: Exclude<Category, 'All'>; count: string; tone: string }[] = [
  { name: 'Books & Stationery', count: '04 products', tone: 'category-books' },
  { name: 'Beauty & Personal Care', count: '04 products', tone: 'category-beauty' },
  { name: 'Fitness & Wellness', count: '04 products', tone: 'category-fitness' },
  { name: 'Electronics', count: '04 products', tone: 'category-tech' },
  { name: 'Fashion & Accessories', count: '04 products', tone: 'category-fashion' },
  { name: 'Home & Living', count: '04 products', tone: 'category-home' },
];

const formatPrice = (price: number) => `₹${price.toLocaleString('en-IN')}`;

function App() {
  const [activeCategory, setActiveCategory] = useState<Category>('All');
  const [search, setSearch] = useState('');
  const [sort, setSort] = useState('featured');
  const [cart, setCart] = useState<CartItem[]>(() => {
    try {
      const savedCart = localStorage.getItem('shopsphere-cart');
      return savedCart ? JSON.parse(savedCart) as CartItem[] : [];
    } catch {
      return [];
    }
  });
  const [cartOpen, setCartOpen] = useState(false);
  const [selectedProduct, setSelectedProduct] = useState<Product | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const [notice, setNotice] = useState('');

  const filteredProducts = useMemo(() => {
    const result = products.filter((product) => {
      const categoryMatch = activeCategory === 'All' || product.category === activeCategory;
      const searchMatch = `${product.name} ${product.category}`.toLowerCase().includes(search.toLowerCase());
      return categoryMatch && searchMatch;
    });
    return [...result].sort((a, b) => {
      if (sort === 'price-low') return a.price - b.price;
      if (sort === 'price-high') return b.price - a.price;
      if (sort === 'rating') return b.rating - a.rating;
      return Number(Boolean(b.tag)) - Number(Boolean(a.tag));
    });
  }, [activeCategory, search, sort]);

  useEffect(() => {
    localStorage.setItem('shopsphere-cart', JSON.stringify(cart));
  }, [cart]);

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

  const updateQuantity = (id: number, amount: number) => setCart((current) => current.flatMap((item) => item.id === id ? (item.quantity + amount > 0 ? [{ ...item, quantity: item.quantity + amount }] : []) : [item]));

  const scrollToShop = () => document.getElementById('shop')?.scrollIntoView({ behavior: 'smooth' });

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
        </nav>
        <div className="header-actions">
          <button className="icon-button" aria-label="Search" onClick={scrollToShop}><Search size={19} /></button>
          <button className="icon-button account-button" aria-label="Account"><UserRound size={19} /></button>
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

        <section className="section categories-section" id="categories"><div className="section-heading"><div><p className="eyebrow">Browse by feeling</p><h2>Find your <em>everyday.</em></h2></div><button className="text-link" onClick={scrollToShop}>View all categories <ArrowRight size={15} /></button></div><div className="category-grid">{categories.map((category) => <button key={category.name} className={`category-card ${category.tone}`} onClick={() => { setActiveCategory(category.name); scrollToShop(); }}><span className="category-number">0{categories.indexOf(category) + 1}</span><div><h3>{category.name}</h3><p>{category.count}</p></div><span className="category-arrow"><ArrowRight size={17} /></span></button>)}</div></section>

        <section className="section shop-section" id="shop"><div className="section-heading shop-heading"><div><p className="eyebrow">The collection</p><h2>Small things, <em>well chosen.</em></h2><p className="section-note">A considered edit of products for your home, body, mind, and the spaces in between.</p></div><span className="product-count">{filteredProducts.length} products</span></div><div className="shop-controls"><div className="filter-pills"><button className={activeCategory === 'All' ? 'active' : ''} onClick={() => setActiveCategory('All')}>All</button>{categories.map((category) => <button key={category.name} className={activeCategory === category.name ? 'active' : ''} onClick={() => setActiveCategory(category.name)}>{category.name}</button>)}</div><label className="sort-select"><span>Sort by</span><select value={sort} onChange={(event) => setSort(event.target.value)}><option value="featured">Featured</option><option value="price-low">Price: Low to high</option><option value="price-high">Price: High to low</option><option value="rating">Top rated</option></select><ChevronDown size={15} /></label></div><div className="search-field"><Search size={18} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search the collection..." />{search && <button onClick={() => setSearch('')}><X size={16} /></button>}</div><div className="product-grid">{filteredProducts.map((product) => <article className="product-card" key={product.id}><div className="product-image-wrap" onClick={() => setSelectedProduct(product)}><img src={product.image} alt={product.name} /><div className="product-overlay"><span>Quick view</span><ArrowRight size={15} /></div>{product.tag && <span className="product-tag">{product.tag}</span>}<button className="wish-button" aria-label={`Save ${product.name}`} onClick={(event) => event.stopPropagation()}><Heart size={17} /></button></div><div className="product-info"><div><p className="product-category">{product.category}</p><h3>{product.name}</h3></div><span className="product-price">{formatPrice(product.price)}</span></div><div className="product-bottom"><span className="rating"><Star size={13} fill="currentColor" /> {product.rating}</span><button className="add-button" onClick={() => addToCart(product)}>Add to bag <Plus size={15} /></button></div></article>)}</div></section>

        <section className="feature-banner" id="about"><div className="feature-content"><p className="eyebrow">The ShopSphere edit</p><h2>Better choices,<br /><em>beautifully simple.</em></h2><p>We believe the things around us shape how we feel. So we choose pieces that are useful, enduring, and quietly lovely — giving you fewer things to love more.</p><button className="light-button">Read our story <ArrowRight size={16} /></button></div><div className="feature-list"><div><span>01</span><p><strong>Considered</strong><br />Every piece earns its place.</p></div><div><span>02</span><p><strong>Honest</strong><br />Good materials, clear prices.</p></div><div><span>03</span><p><strong>Enduring</strong><br />Made for more than one season.</p></div></div></section>

        <section className="section testimonial-section"><p className="eyebrow centered">From the community</p><h2 className="centered-heading">“The kind of store that makes<br /><em>everyday feel special.”</em></h2><div className="testimonial-meta"><div className="avatar">PD</div><div><strong>Priya D.</strong><span>Verified customer · Mumbai</span></div><div className="stars"><Star size={14} fill="currentColor" /><Star size={14} fill="currentColor" /><Star size={14} fill="currentColor" /><Star size={14} fill="currentColor" /><Star size={14} fill="currentColor" /></div></div></section>
        <section className="newsletter-section" id="journal"><div><p className="eyebrow">A note from us</p><h2>Good things, <em>in your inbox.</em></h2><p>A little inspiration, new arrivals, and stories about living with less — but better.</p></div><form onSubmit={(event) => { event.preventDefault(); setNotice('You are on the list. Welcome to ShopSphere.'); }}><input type="email" required placeholder="Your email address" aria-label="Your email address" /><button type="submit">Subscribe <ArrowRight size={16} /></button></form></section>
      </main>

      <footer className="site-footer"><div className="footer-main"><div className="footer-brand"><a className="brand" href="#top"><span className="brand-mark"><Sparkles size={17} /></span><span>Shop<span>Sphere</span></span></a><p>Thoughtful goods for<br />everyday living.</p></div><div className="footer-links"><div><strong>Explore</strong><a href="#shop">Shop all</a><a href="#categories">Collections</a><a href="#about">Our story</a></div><div><strong>Help</strong><a href="#top">Shipping & returns</a><a href="#top">Contact us</a><a href="#top">FAQ</a></div><div><strong>Follow along</strong><a href="#top">Instagram</a><a href="#top">Pinterest</a><a href="#top">Journal</a></div></div></div><div className="footer-bottom"><span>© 2025 ShopSphere. Made for everyday.</span><span>India · INR ₹</span><span>Privacy &nbsp; Terms</span></div></footer>

      {selectedProduct && <div className="modal-backdrop" onClick={() => setSelectedProduct(null)}><div className="product-modal" onClick={(event) => event.stopPropagation()}><button className="modal-close" onClick={() => setSelectedProduct(null)}><X size={19} /></button><img src={selectedProduct.image} alt={selectedProduct.name} /><div className="modal-copy"><p className="product-category">{selectedProduct.category}</p><h2>{selectedProduct.name}</h2><div className="modal-rating"><span className="rating"><Star size={14} fill="currentColor" /> {selectedProduct.rating}</span><span>In stock · Ships in 2–4 days</span></div><p>{selectedProduct.description}</p><strong className="modal-price">{formatPrice(selectedProduct.price)}</strong><button className="primary-button full-button" onClick={() => { addToCart(selectedProduct); setSelectedProduct(null); setCartOpen(true); }}>Add to bag <ShoppingBag size={17} /></button></div></div></div>}
      {cartOpen && <div className="drawer-backdrop" onClick={() => setCartOpen(false)}><aside className="cart-drawer" onClick={(event) => event.stopPropagation()}><div className="drawer-head"><div><p className="eyebrow">Your selection</p><h2>Your bag <span>({cartCount})</span></h2></div><button className="modal-close" onClick={() => setCartOpen(false)}><X size={19} /></button></div>{cart.length === 0 ? <div className="empty-cart"><ShoppingBag size={30} /><h3>Your bag is waiting</h3><p>Find something lovely for your everyday.</p><button className="primary-button" onClick={() => { setCartOpen(false); scrollToShop(); }}>Explore the collection</button></div> : <><div className="cart-items">{cart.map((item) => <div className="cart-item" key={item.id}><img src={item.image} alt={item.name} /><div><p className="product-category">{item.category}</p><h3>{item.name}</h3><strong>{formatPrice(item.price)}</strong><div className="quantity"><button onClick={() => updateQuantity(item.id, -1)}><Minus size={13} /></button><span>{item.quantity}</span><button onClick={() => updateQuantity(item.id, 1)}><Plus size={13} /></button></div></div></div>)}</div><div className="cart-summary"><div><span>Subtotal</span><strong>{formatPrice(subtotal)}</strong></div><div><span>Shipping</span><strong>{shipping === 0 ? 'Free' : formatPrice(shipping)}</strong></div><div className="summary-total"><span>Total</span><strong>{formatPrice(subtotal + shipping)}</strong></div><button className="primary-button full-button" onClick={() => setNotice('Checkout is ready for your customer details.')}>Continue to checkout <ArrowRight size={16} /></button><p className="secure-note"><Check size={14} /> Secure checkout · Demo mode</p></div></>}</aside></div>}
    </div>
  );
}

export default App;
