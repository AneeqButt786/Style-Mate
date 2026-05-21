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
