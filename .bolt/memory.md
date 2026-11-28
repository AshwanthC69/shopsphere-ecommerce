# Project memory

## Product intent & audience

- ShopSphere: full-stack, production-ready e-commerce platform with customer and admin portals.
- PostgreSQL database, REST APIs, Docker config optimized for AWS deployment.
- Customer storefront includes catalog browsing, search, filters, sorting, quick view, wishlist, and shopping bag.

## Brand personality & voice

- Professional, polished e-commerce experience; production-quality output expected.
- Communicates implementation changes factually and concisely.

## Visual design & UX direction

- Built with Vite + React, Tailwind CSS, JSX syntax, React hooks.
- Icons from `lucide-react`; no extra UI/icon packages unless explicitly requested.
- Imports use `@/` path alias (maps to `src/`).
- Storefront features: filters, search, sorting, quick view, wishlist, bag, and product interactions.
- Product images are PNG files referenced through a centralized image map.
- Layout and styling preserved across content updates; changes should not alter existing design.

## Decisions, constraints & rationale

- Centralized image map connects product entries to uploaded PNG files.
- Database seed paths kept in sync with the image map for catalog consistency.
- Missing image files routed to local placeholder rather than leaving broken references.
- Production build must pass with no broken image references.
- One product (`small-gardens-handbook.png`) remains on placeholder because the file is absent from uploaded assets.

## Open questions & assumptions

- `small-gardens-handbook.png` is still missing; placeholder used temporarily. Needs upload or replacement asset to finalize.
- Product catalog assumed to contain ~24 items based on uploaded filenames.