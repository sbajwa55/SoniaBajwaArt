# Sonia Bajwa Art - Product Requirements Document

## Original Problem Statement
Build a website for Sonia Bajwa with domain name SoniaBajwaArt.com, where she can sell paintings and create custom art (decoupage, beads) on demand. Features 5 category sections (Oil, Acrylic, Watercolor, Mixed Media, Other) plus an "All" section. Admin section for CRUD operations on paintings. Custom order form with color type, size selection, and description.

## User Choices/Inputs
- Payment Integration: PayPal (sandbox mode for testing)
- Admin Authentication: JWT-based login
- Design Style: Modern gallery style (bold contrasts, contemporary feel)
- Initial Images: 5 paintings provided by user + 1 placeholder

## User Personas
1. **Art Collectors** - Browse gallery, purchase existing paintings
2. **Custom Order Customers** - Commission custom artwork with specific requirements
3. **Admin (Sonia)** - Manage paintings, view orders, track purchases

## Core Requirements (Static)
- [x] Gallery with 6 category filters
- [x] Individual painting detail pages
- [x] Buy existing artwork flow
- [x] Custom order form (color type, size, description)
- [x] Admin authentication (JWT)
- [x] Admin CRUD for paintings
- [x] Contact information display
- [x] PayPal integration (sandbox)

## What's Been Implemented (Jan 2026)
- **Backend (FastAPI + MongoDB)**
  - Painting CRUD endpoints with auth protection
  - Custom order creation and management
  - Purchase tracking system
  - JWT authentication
  - Contact info endpoint
  - Seed data with 6 paintings

- **Frontend (React + Tailwind + Shadcn)**
  - Homepage with hero section, featured works, about artist
  - Gallery with category filtering (All, Oil, Acrylic, Watercolor, Mixed Media, Other)
  - Painting detail page with purchase modal
  - Custom order form with all required fields
  - Admin login page
  - Admin dashboard (Paintings, Custom Orders, Purchases tabs)
  - Contact page with email, phone, address
  - Modern gallery aesthetic (Playfair Display + Manrope fonts)

## Test Results
- Backend: 100% (24/24 tests passed)
- Frontend: 95% (minor dropdown automation issue only)

## Prioritized Backlog
### P0 (Critical) - DONE
- [x] Core gallery functionality
- [x] Category filtering
- [x] Admin authentication
- [x] Custom order form

### P1 (Important) - Future
- [ ] Full PayPal checkout integration with real credentials
- [ ] Email notifications for orders
- [ ] Image upload feature for admin
- [ ] Order status email updates

### P2 (Nice to Have) - Future
- [ ] Customer accounts
- [ ] Wishlist functionality
- [ ] Reviews/testimonials section
- [ ] Social media integration
- [ ] SEO optimization

## Contact Information
- Email: bajwahomegoods@gmail.com
- Phone: 724-272-8378
- Address: 334 Green Fields Drive, Cranberry Township, PA 16066

## Admin Credentials
- Email: admin@soniabajwaart.com
- Password: SoniaArt2024!

## Update - Jan 2026 (Newsletter Feature)
- Added newsletter signup form in footer
- Backend API: /api/newsletter/subscribe (POST), /api/newsletter/subscribers (GET - admin only)
- Admin dashboard now has Newsletter tab to view all subscribers
- Duplicate email prevention implemented

## Update - Jan 2026 (Reviews & Rating Feature)
- Added star rating system (1-5 stars, ***** being best)
- Visitors can leave reviews with name (or Anonymous) and comment
- Reviews show date added alongside reviewer info
- Average rating displayed at top of reviews section
- Backend API: /api/reviews (POST), /api/reviews/{painting_id} (GET), /api/reviews/{painting_id}/stats (GET)
- Admin can delete reviews via API
