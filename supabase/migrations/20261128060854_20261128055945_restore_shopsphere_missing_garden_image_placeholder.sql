/*
# Restore placeholder for unavailable garden handbook image

1. Changed Data
- Sets the Small Gardens Handbook image path to the local ShopSphere placeholder because its dedicated file is not present in the project assets.

2. Safety
- Only the image path and update timestamp change.
- No product, customer, order, or inventory data is modified.
*/

UPDATE public.shopsphere_products
SET image_path = '/images/products/product-placeholder.svg', updated_at = now()
WHERE sku = 'SS-BOOK-002';