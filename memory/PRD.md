# StyleMate — Product Requirements Document

## Problem Statement
Build a complete production-style AI-powered web application called **StyleMate – AI-Enhanced Online Clothing Store**. Users browse clothing, get personalized recommendations, use an AI fashion assistant, experience AI virtual try-on, save preferences, and shop end-to-end.

## Stack
- Backend: FastAPI + MongoDB (Motor)
- Frontend: React 19 + Tailwind + shadcn/ui + sonner
- AI: GPT-5.2 (assistant) and Gemini Nano Banana (try-on) via Emergent Universal Key (emergentintegrations)
- Auth: JWT + bcrypt

## User Personas
- **Fashion-aware shopper** seeking curated minimalist pieces and wanting to "see it on me" before buying.
- **Style explorer** who wants outfit advice for occasions, capsule wardrobes, color pairings.

## Implemented in v3 (2026-02 — iteration 3)
- **Stripe Checkout payment flow** — POST /api/payments/checkout (server-side price calc, payment_transactions snapshot, returns Stripe-hosted URL), GET /api/payments/status (with cached fallback when emergent Stripe gateway lags), POST /api/webhook/stripe, /checkout/success page with polling. Visa/Mastercard/Amex all supported.
- **Inventory deduction** on order placement (rejects orders with insufficient stock)
- **Resend email notifications** — order confirmation (POST /orders + Stripe success path), status-change email (PATCH /admin/orders/{id}/status). Beautiful HTML templates with inline CSS in `email_templates.py`. Idempotent "unchanged" short-circuit when status didn't change.
- **Outfit rating game (Style Deck)** — /game page with Tinder-style swipe, deck auto-paired by category (Tops+Bottoms ± Outerwear, or Dresses). Endpoints: /outfits/deck, /outfits/rate.
- **Trend analytics** — GET /admin/trends aggregates love_rate, top tags / colors / categories from outfit ratings.
- **Admin user management** — PATCH /admin/users/{id} (role toggle), DELETE /admin/users/{id} (with cascade: cart/wishlist/outfit_ratings/chat_sessions). Self-protection: can't demote/delete yourself.
- **Analytics pie polish** — always returns all 5 statuses (confirmed/processing/shipped/delivered/cancelled) even if count = 0.

Tests: 80/80 backend pass after 3 bug-fix iteration (TestEmails, TestStripeCheckout, regression).

## Implemented in v2 (2026-02 — iteration 2)
- **Admin dashboard** (`/admin`) — analytics with revenue line chart, status pie, top products bar
- **Admin product CRUD** (`/admin/products`) — create/edit/delete with cascade cleanup of cart/wishlist/reviews
- **Admin orders** (`/admin/orders`) — list with user info, status select (confirmed/processing/shipped/delivered/cancelled)
- **Admin users** (`/admin/users`) — directory view
- **Reviews & ratings** — 1-5 stars, comments, per-product rating summary, embedded on product detail
- **Order tracking statuses** — full status lifecycle (validated whitelist, PATCH endpoint)
- **Dark/light theme toggle** — CSS-variable driven, persists in localStorage, transitions all surfaces
- **AI image-similarity search** — upload an image on shop page → Gemini Vision returns tags → matched against catalog tags
- **Voice-enabled assistant** — Web Speech API mic button on /assistant
- **Seeded admin accounts**: admin@stylemate.io / admin123 and tester@stylemate.io / stylemate123 (also promoted to admin)

Tests: 48/48 backend pass (27 new + 21 regression). Frontend smoke verified.

## Implemented in v1 (MVP) — 2026-02
- Auth (register / login / me) with JWT + bcrypt
- Product catalog (12 seeded pieces) with images, sizes, tags, categories
- Shop with filters (category, gender, brand, color, size, price, search)
- Product detail page with image gallery, size picker, recommendations
- Cart (add / remove / view) and Wishlist (toggle)
- Checkout flow → Orders (with clear cart on success)
- AI Fashion Assistant (GPT-5.2, persisted chat history per session)
- AI Virtual Try-On (Gemini Nano Banana: user photo + garment → photoreal try-on, history per user)
- Personalized "For You" recommendations (content-based cosine on tags+category+color)
- Premium UI: Playfair Display + Outfit, sticky glass header, brutalist square buttons, AI panel surfaces, animations, skeletons, toasts
- Pages: Home, Shop, Product, Cart, Wishlist, Try-On, Assistant, Profile, Login, Register

## Backlog (P1)
- Admin panel (CRUD products, manage users/orders, analytics)
- Reviews & ratings
- Order tracking statuses
- Voice-enabled assistant
- Image similarity search
- Dark/light mode toggle
- Outfit rating game

## Next Action Items
- v2: Admin dashboard with analytics
- Add Stripe checkout
- Add product image upload (currently URL-only)
