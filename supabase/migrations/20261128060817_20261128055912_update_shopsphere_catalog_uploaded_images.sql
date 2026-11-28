/*
# Connect uploaded ShopSphere product images

1. Changed Data
- Updates all twenty-four catalogue products to their matching local image path.
- Removes placeholder paths from the seeded product records now that dedicated assets exist.

2. Safety
- Only `image_path` and `updated_at` are changed.
- Prices, stock, product metadata, customer data, and order history remain unchanged.
*/

UPDATE public.shopsphere_products AS p
SET image_path = v.image_path, updated_at = now()
FROM (VALUES
('SS-BOOK-001','/images/products/linen-notebook-set.png'),
('SS-BOOK-002','/images/products/small-gardens-handbook.png'),
('SS-BOOK-003','/images/products/kitchen-atlas-cookbook.png'),
('SS-BOOK-004','/images/products/the-quiet-algorithm.png'),
('SS-BEAU-001','/images/products/bamboo-skincare-kit.png'),
('SS-BEAU-002','/images/products/cedar-sage-candle.png'),
('SS-BEAU-003','/images/products/velvet-lip-tint-set.png'),
('SS-BEAU-004','/images/products/dew-hydrating-serum.png'),
('SS-FIT-001','/images/products/ironcore-dumbbell-pair.png'),
('SS-FIT-002','/images/products/summit-insulated-bottle.png'),
('SS-FIT-003','/images/products/flow-yoga-mat.png'),
('SS-FIT-004','/images/products/stride-running-shoes.png'),
('SS-TECH-001','/images/products/aurora-wireless-headphones.png'),
('SS-TECH-002','/images/products/voltedge-power-bank.png'),
('SS-TECH-003','/images/products/nimbus-bluetooth-speaker.png'),
('SS-TECH-004','/images/products/pulse-smartwatch.png'),
('SS-FASH-001','/images/products/everyday-leather-sneakers.png'),
('SS-FASH-002','/images/products/harbor-denim-jacket.png'),
('SS-FASH-003','/images/products/solstice-sunglasses.png'),
('SS-FASH-004','/images/products/meridian-canvas-backpack.png'),
('SS-HOME-001','/images/products/terra-planter-trio.png'),
('SS-HOME-002','/images/products/arc-desk-lamp.png'),
('SS-HOME-003','/images/products/linen-throw-blanket.png'),
('SS-HOME-004','/images/products/ember-ceramic-mug-set.png')
) AS v(sku, image_path)
WHERE p.sku = v.sku;