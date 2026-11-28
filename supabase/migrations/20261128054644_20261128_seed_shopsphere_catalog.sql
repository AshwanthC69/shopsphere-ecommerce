/*
# Seed ShopSphere demonstration catalogue

1. Seeded Data
- Six ShopSphere categories are inserted by stable slug.
- Twenty-four demonstration products are inserted with stable SKUs, INR prices, stock counts, ratings, feature flags, and image paths.

2. Safety
- Inserts are conflict-safe and do not overwrite existing catalogue edits.
- No customer, payment, or authentication records are created.

3. Notes
- The five supplied image assets are used directly for their matching products.
- The remaining demonstration products use the shared hero asset until their dedicated product photography is added.
*/

INSERT INTO public.shopsphere_categories (name, slug) VALUES
('Books & Stationery', 'books-stationery'),
('Beauty & Personal Care', 'beauty-personal-care'),
('Fitness & Wellness', 'fitness-wellness'),
('Electronics', 'electronics'),
('Fashion & Accessories', 'fashion-accessories'),
('Home & Living', 'home-living')
ON CONFLICT (slug) DO NOTHING;

INSERT INTO public.shopsphere_products (category_id, name, slug, description, sku, price_paise, stock_quantity, image_path, rating, is_featured)
SELECT c.id, v.name, v.slug, v.description, v.sku, v.price_paise, v.stock_quantity, v.image_path, v.rating, v.is_featured
FROM (VALUES
('Books & Stationery','Linen Notebook Set','linen-notebook-set','Three beautifully bound notebooks for thoughts worth keeping.','SS-BOOK-001',129900,42,'/images/products/linen-notebook-set.png',4.9,true),
('Books & Stationery','Small Gardens Handbook','small-gardens-handbook','Thoughtful ideas for growing something lovely in any space.','SS-BOOK-002',149900,28,'/images/products/kitchen-atlas-cookbook.png',4.8,false),
('Books & Stationery','Kitchen Atlas Cookbook','kitchen-atlas-cookbook','A generous guide to seasonal cooking and gathering around the table.','SS-BOOK-003',189900,35,'/images/products/kitchen-atlas-cookbook.png',4.8,true),
('Books & Stationery','The Quiet Algorithm','the-quiet-algorithm','A considered essay on technology, attention, and living well.','SS-BOOK-004',99900,21,'/images/products/the-quiet-algorithm.png',4.7,false),
('Beauty & Personal Care','Bamboo Skincare Kit','bamboo-skincare-kit','A calm, uncomplicated ritual made with plant-derived ingredients.','SS-BEAU-001',219900,34,'/images/products/bamboo-skincare-kit.png',4.9,true),
('Beauty & Personal Care','Cedar & Sage Candle','cedar-sage-candle','A warm, grounding scent for slower evenings.','SS-BEAU-002',89900,55,'/images/products/bamboo-skincare-kit.png',4.6,false),
('Beauty & Personal Care','Velvet Lip Tint Set','velvet-lip-tint-set','Three soft, buildable shades with a comfortable finish.','SS-BEAU-003',119900,25,'/images/products/bamboo-skincare-kit.png',4.7,false),
('Beauty & Personal Care','Dew Hydrating Serum','dew-hydrating-serum','A light daily layer for skin that feels refreshed and cared for.','SS-BEAU-004',159900,18,'/images/products/bamboo-skincare-kit.png',4.8,true),
('Fitness & Wellness','IronCore Dumbbell Pair','ironcore-dumbbell-pair','Compact, considered strength training for a more capable everyday.','SS-FIT-001',329900,16,'/images/hero.png',4.6,false),
('Fitness & Wellness','Summit Insulated Bottle','summit-insulated-bottle','Cold for hours, easy to carry, and made for the daily ritual.','SS-FIT-002',139900,49,'/images/hero.png',4.9,true),
('Fitness & Wellness','Flow Yoga Mat','flow-yoga-mat','A supportive, quietly beautiful foundation for your practice.','SS-FIT-003',179900,31,'/images/hero.png',4.8,false),
('Fitness & Wellness','Stride Running Shoes','stride-running-shoes','Responsive comfort for morning miles and new routes.','SS-FIT-004',449900,14,'/images/hero.png',4.7,false),
('Electronics','Aurora Wireless Headphones','aurora-wireless-headphones','Immersive sound with a calm, comfortable silhouette.','SS-TECH-001',649900,19,'/images/hero.png',4.8,true),
('Electronics','VoltEdge Power Bank','voltedge-power-bank','Reliable power for commutes, weekends, and the unexpected.','SS-TECH-002',189900,37,'/images/hero.png',4.6,false),
('Electronics','Nimbus Bluetooth Speaker','nimbus-bluetooth-speaker','Room-filling sound in a compact, easygoing form.','SS-TECH-003',299900,23,'/images/hero.png',4.7,false),
('Electronics','Pulse Smartwatch','pulse-smartwatch','Helpful daily insights without adding noise to your day.','SS-TECH-004',799900,11,'/images/hero.png',4.5,false),
('Fashion & Accessories','Everyday Leather Sneakers','everyday-leather-sneakers','An easy, polished pair built for all-day movement.','SS-FASH-001',389900,22,'/images/hero.png',4.8,true),
('Fashion & Accessories','Harbor Denim Jacket','harbor-denim-jacket','A dependable layer with a softly structured fit.','SS-FASH-002',299900,17,'/images/hero.png',4.7,false),
('Fashion & Accessories','Solstice Sunglasses','solstice-sunglasses','A classic frame with a warm, modern point of view.','SS-FASH-003',169900,29,'/images/hero.png',4.6,false),
('Fashion & Accessories','Meridian Canvas Backpack','meridian-canvas-backpack','Room for the essentials, designed to go wherever you do.','SS-FASH-004',249900,26,'/images/hero.png',4.9,true),
('Home & Living','Terra Planter Trio','terra-planter-trio','Three tactile planters for a little more green at home.','SS-HOME-001',179900,24,'/images/hero.png',4.8,false),
('Home & Living','Arc Desk Lamp','arc-desk-lamp','Warm, focused light for work, reading, and making.','SS-HOME-002',229900,15,'/images/hero.png',4.7,false),
('Home & Living','Linen Throw Blanket','linen-throw-blanket','An airy layer of comfort for the sofa or the end of the bed.','SS-HOME-003',269900,12,'/images/hero.png',4.9,true),
('Home & Living','Ember Ceramic Mug Set','ember-ceramic-mug-set','A pair of hand-feeling mugs for the first cup and the last.','SS-HOME-004',119900,38,'/images/hero.png',4.8,false)
) AS v(category_name,name,slug,description,sku,price_paise,stock_quantity,image_path,rating,is_featured)
JOIN public.shopsphere_categories c ON c.name = v.category_name
ON CONFLICT (sku) DO NOTHING;