/*
# Use placeholders for unavailable ShopSphere product photography

1. Changed Data
- Updates the demonstration catalogue records that previously referenced another product or the homepage hero asset.
- Every unavailable product now points to `/images/products/product-placeholder.svg`.

2. Safety
- No product names, prices, stock counts, or customer data are changed.
- Existing uploaded image paths for Linen Notebook Set, Kitchen Atlas Cookbook, The Quiet Algorithm, and Bamboo Skincare Kit remain unchanged.

3. Notes
- When a dedicated local image is uploaded later, update only that product's image path to its descriptive filename.
*/

UPDATE public.shopsphere_products
SET image_path = '/images/products/product-placeholder.svg', updated_at = now()
WHERE sku IN (
  'SS-BOOK-002',
  'SS-BEAU-002', 'SS-BEAU-003', 'SS-BEAU-004',
  'SS-FIT-001', 'SS-FIT-002', 'SS-FIT-003', 'SS-FIT-004',
  'SS-TECH-001', 'SS-TECH-002', 'SS-TECH-003', 'SS-TECH-004',
  'SS-FASH-001', 'SS-FASH-002', 'SS-FASH-003', 'SS-FASH-004',
  'SS-HOME-001', 'SS-HOME-002', 'SS-HOME-003', 'SS-HOME-004'
);