from fastapi import FastAPI, APIRouter, HTTPException, Depends, status, UploadFile, File
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional
import uuid
from datetime import datetime, timezone, timedelta
import jwt
import bcrypt
import shutil
import resend
import asyncio
import csv
import io
from datetime import datetime, timezone, timedelta

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# Create uploads directory
UPLOADS_DIR = ROOT_DIR / 'uploads'
UPLOADS_DIR.mkdir(exist_ok=True)

# Resend configuration
resend.api_key = os.environ.get('RESEND_API_KEY', '')
SENDER_EMAIL = os.environ.get('SENDER_EMAIL', 'onboarding@resend.dev')
CONTACT_EMAIL = os.environ.get('CONTACT_EMAIL', 'bajwahomegoods@gmail.com')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# JWT Configuration
JWT_SECRET = os.environ.get('JWT_SECRET', 'soniabajwaart-secret-key-2024')
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24

# Admin credentials
ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL', 'admin@soniabajwaart.com')
ADMIN_PASSWORD_HASH = bcrypt.hashpw(
    os.environ.get('ADMIN_PASSWORD', 'SoniaArt2024!').encode('utf-8'),
    bcrypt.gensalt()
).decode('utf-8')

# Create the main app
app = FastAPI(title="Sonia Bajwa Art API")

# Mount static files for uploads
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Security
security = HTTPBearer()

# ==================== Models ====================

class Painting(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    description: str
    category: str  # Oil, Acrylic, Watercolor, Mixed Media, Other
    image_url: str
    price: float
    is_available: bool = True
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class PaintingCreate(BaseModel):
    title: str
    description: str
    category: str
    image_url: str
    price: float
    is_available: bool = True

class PaintingUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    image_url: Optional[str] = None
    price: Optional[float] = None
    is_available: Optional[bool] = None

class CustomOrder(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    customer_name: str
    customer_email: str
    customer_phone: Optional[str] = None
    color_type: str  # water, oil, acrylic, ink, other
    size: str  # small, medium, large
    description: str
    price: float
    status: str = "pending"  # pending, accepted, in_progress, completed, cancelled
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class CustomOrderCreate(BaseModel):
    customer_name: str
    customer_email: str
    customer_phone: str
    color_type: str
    size: str
    description: str

class Purchase(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    painting_id: str
    customer_name: str
    customer_email: str
    customer_phone: Optional[str] = None
    amount: float
    paypal_order_id: Optional[str] = None
    status: str = "pending"  # pending, paid, shipped, completed
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class PurchaseCreate(BaseModel):
    painting_id: str
    customer_name: str
    customer_email: str
    customer_phone: str

class AdminLogin(BaseModel):
    email: str
    password: str

class NewsletterSubscriber(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    email: str
    name: Optional[str] = None
    subscribed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class NewsletterSubscribe(BaseModel):
    email: str
    name: Optional[str] = None

class PaintingReview(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    painting_id: str
    reviewer_name: str = "Anonymous"
    rating: int = Field(ge=1, le=5)  # 1-5 stars
    comment: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class PaintingReviewCreate(BaseModel):
    painting_id: str
    reviewer_name: Optional[str] = "Anonymous"
    rating: int = Field(ge=1, le=5)
    comment: str

class ContactForm(BaseModel):
    name: str
    email: str
    subject: str
    message: str

class UserRegister(BaseModel):
    name: str
    email: str
    password: str
    phone: Optional[str] = None
    address: Optional[str] = None
    other: Optional[str] = None

class UserLogin(BaseModel):
    email: str
    password: str

class UserProfile(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    email: str
    phone: Optional[str] = None
    address: Optional[str] = None
    other: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class UserProfileUpdate(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    other: Optional[str] = None

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

class ChangePassword(BaseModel):
    current_password: str
    new_password: str

# ==================== Auth Helpers ====================

def create_token(email: str) -> str:
    expiration = datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRATION_HOURS)
    payload = {
        "sub": email,
        "exp": expiration,
        "iat": datetime.now(timezone.utc)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)) -> str:
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload.get("sub")
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

# ==================== Pricing ====================

SIZE_PRICES = {
    "small": 50.0,   # 4x8
    "medium": 100.0,  # 12x12
    "large": 150.0   # 24x36
}

def get_custom_order_price(size: str) -> float:
    return SIZE_PRICES.get(size.lower(), 100.0)

# ==================== Routes ====================

@api_router.get("/")
async def root():
    return {"message": "Welcome to Sonia Bajwa Art API"}

# Auth Routes
@api_router.post("/auth/login", response_model=TokenResponse)
async def admin_login(login: AdminLogin):
    if login.email != ADMIN_EMAIL:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    if not bcrypt.checkpw(login.password.encode('utf-8'), ADMIN_PASSWORD_HASH.encode('utf-8')):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    token = create_token(login.email)
    return TokenResponse(access_token=token)

@api_router.get("/auth/verify")
async def verify_auth(email: str = Depends(verify_token)):
    return {"email": email, "verified": True}

# User Registration & Login
@api_router.post("/users/register", response_model=UserProfile)
async def register_user(user: UserRegister):
    # Check if email already exists
    existing = await db.users.find_one({"email": user.email.lower()}, {"_id": 0})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Hash password
    password_hash = bcrypt.hashpw(user.password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    
    # Create user profile
    user_profile = UserProfile(
        name=user.name,
        email=user.email.lower(),
        phone=user.phone,
        address=user.address,
        other=user.other
    )
    
    # Store user with password
    doc = user_profile.model_dump()
    doc['password_hash'] = password_hash
    doc['created_at'] = doc['created_at'].isoformat()
    await db.users.insert_one(doc)
    
    return user_profile

@api_router.post("/users/login")
async def login_user(login: UserLogin):
    user = await db.users.find_one({"email": login.email.lower()}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    if not bcrypt.checkpw(login.password.encode('utf-8'), user['password_hash'].encode('utf-8')):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    token = create_token(user['email'])
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user['id'],
            "name": user['name'],
            "email": user['email'],
            "phone": user.get('phone'),
            "address": user.get('address'),
            "other": user.get('other')
        }
    }

@api_router.get("/users/profile")
async def get_user_profile(email: str = Depends(verify_token)):
    user = await db.users.find_one({"email": email.lower()}, {"_id": 0, "password_hash": 0})
    if not user:
        # Check if it's admin
        if email == ADMIN_EMAIL:
            return {"email": email, "is_admin": True}
        raise HTTPException(status_code=404, detail="User not found")
    
    if isinstance(user.get('created_at'), str):
        user['created_at'] = datetime.fromisoformat(user['created_at'])
    return user

@api_router.put("/users/profile")
async def update_user_profile(update: UserProfileUpdate, email: str = Depends(verify_token)):
    update_data = {k: v for k, v in update.model_dump().items() if v is not None}
    if not update_data:
        raise HTTPException(status_code=400, detail="No update data provided")
    
    result = await db.users.update_one({"email": email.lower()}, {"$set": update_data})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="User not found")
    
    user = await db.users.find_one({"email": email.lower()}, {"_id": 0, "password_hash": 0})
    return user

@api_router.post("/auth/change-password")
async def change_password(data: ChangePassword, email: str = Depends(verify_token)):
    global ADMIN_PASSWORD_HASH
    
    # Verify current password
    if not bcrypt.checkpw(data.current_password.encode('utf-8'), ADMIN_PASSWORD_HASH.encode('utf-8')):
        raise HTTPException(status_code=401, detail="Current password is incorrect")
    
    # Validate new password
    if len(data.new_password) < 6:
        raise HTTPException(status_code=400, detail="New password must be at least 6 characters")
    
    # Hash and store new password
    ADMIN_PASSWORD_HASH = bcrypt.hashpw(data.new_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    
    # Also save to database for persistence
    await db.admin_settings.update_one(
        {"key": "admin_password_hash"},
        {"$set": {"value": ADMIN_PASSWORD_HASH}},
        upsert=True
    )
    
    return {"message": "Password changed successfully"}

# Image Upload Route
@api_router.post("/upload")
async def upload_image(file: UploadFile = File(...), email: str = Depends(verify_token)):
    # Validate file type
    allowed_types = ["image/jpeg", "image/png", "image/gif", "image/webp"]
    if file.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Invalid file type. Allowed: JPG, PNG, GIF, WEBP")
    
    # Generate unique filename
    file_ext = file.filename.split('.')[-1] if '.' in file.filename else 'jpg'
    unique_filename = f"{uuid.uuid4()}.{file_ext}"
    file_path = UPLOADS_DIR / unique_filename
    
    # Save file
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save file: {str(e)}")
    
    # Return the URL path
    return {"filename": unique_filename, "url": f"/uploads/{unique_filename}"}

# Painting Routes
@api_router.get("/paintings", response_model=List[Painting])
async def get_paintings(category: Optional[str] = None):
    query = {}
    if category and category.lower() != "all":
        query["category"] = category
    
    paintings = await db.paintings.find(query, {"_id": 0}).to_list(100)
    for p in paintings:
        if isinstance(p.get('created_at'), str):
            p['created_at'] = datetime.fromisoformat(p['created_at'])
    return paintings

@api_router.get("/paintings/{painting_id}", response_model=Painting)
async def get_painting(painting_id: str):
    painting = await db.paintings.find_one({"id": painting_id}, {"_id": 0})
    if not painting:
        raise HTTPException(status_code=404, detail="Painting not found")
    if isinstance(painting.get('created_at'), str):
        painting['created_at'] = datetime.fromisoformat(painting['created_at'])
    return painting

@api_router.post("/paintings", response_model=Painting)
async def create_painting(painting: PaintingCreate, email: str = Depends(verify_token)):
    painting_obj = Painting(**painting.model_dump())
    doc = painting_obj.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.paintings.insert_one(doc)
    return painting_obj

@api_router.put("/paintings/{painting_id}", response_model=Painting)
async def update_painting(painting_id: str, update: PaintingUpdate, email: str = Depends(verify_token)):
    update_data = {k: v for k, v in update.model_dump().items() if v is not None}
    if not update_data:
        raise HTTPException(status_code=400, detail="No update data provided")
    
    result = await db.paintings.update_one({"id": painting_id}, {"$set": update_data})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Painting not found")
    
    painting = await db.paintings.find_one({"id": painting_id}, {"_id": 0})
    if isinstance(painting.get('created_at'), str):
        painting['created_at'] = datetime.fromisoformat(painting['created_at'])
    return painting

@api_router.delete("/paintings/{painting_id}")
async def delete_painting(painting_id: str, email: str = Depends(verify_token)):
    result = await db.paintings.delete_one({"id": painting_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Painting not found")
    return {"message": "Painting deleted successfully"}

# Custom Order Routes
@api_router.post("/orders/custom", response_model=CustomOrder)
async def create_custom_order(order: CustomOrderCreate):
    price = get_custom_order_price(order.size)
    order_obj = CustomOrder(**order.model_dump(), price=price)
    doc = order_obj.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.custom_orders.insert_one(doc)
    return order_obj

@api_router.get("/orders/custom", response_model=List[CustomOrder])
async def get_custom_orders(email: str = Depends(verify_token)):
    orders = await db.custom_orders.find({}, {"_id": 0}).to_list(100)
    for o in orders:
        if isinstance(o.get('created_at'), str):
            o['created_at'] = datetime.fromisoformat(o['created_at'])
    return orders

@api_router.put("/orders/custom/{order_id}/status")
async def update_custom_order_status(order_id: str, status: str, email: str = Depends(verify_token)):
    result = await db.custom_orders.update_one({"id": order_id}, {"$set": {"status": status}})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Order not found")
    return {"message": "Order status updated"}

# Purchase Routes
@api_router.post("/purchases", response_model=Purchase)
async def create_purchase(purchase: PurchaseCreate):
    painting = await db.paintings.find_one({"id": purchase.painting_id}, {"_id": 0})
    if not painting:
        raise HTTPException(status_code=404, detail="Painting not found")
    if not painting.get('is_available', True):
        raise HTTPException(status_code=400, detail="Painting is not available")
    
    purchase_obj = Purchase(**purchase.model_dump(), amount=painting['price'])
    doc = purchase_obj.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.purchases.insert_one(doc)
    return purchase_obj

@api_router.get("/purchases", response_model=List[Purchase])
async def get_purchases(email: str = Depends(verify_token)):
    purchases = await db.purchases.find({}, {"_id": 0}).to_list(100)
    for p in purchases:
        if isinstance(p.get('created_at'), str):
            p['created_at'] = datetime.fromisoformat(p['created_at'])
    return purchases

@api_router.put("/purchases/{purchase_id}/status")
async def update_purchase_status(purchase_id: str, status: str, paypal_order_id: Optional[str] = None, email: str = Depends(verify_token)):
    update_data = {"status": status}
    if paypal_order_id:
        update_data["paypal_order_id"] = paypal_order_id
    
    result = await db.purchases.update_one({"id": purchase_id}, {"$set": update_data})
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Purchase not found")
    
    # Mark painting as unavailable if paid
    if status == "paid":
        purchase = await db.purchases.find_one({"id": purchase_id}, {"_id": 0})
        if purchase:
            await db.paintings.update_one({"id": purchase['painting_id']}, {"$set": {"is_available": False}})
    
    return {"message": "Purchase status updated"}

# PayPal webhook (simplified)
@api_router.post("/paypal/webhook")
async def paypal_webhook(payload: dict):
    # In production, verify webhook signature
    event_type = payload.get("event_type", "")
    if event_type == "CHECKOUT.ORDER.APPROVED":
        resource = payload.get("resource", {})
        order_id = resource.get("id")
        # Update purchase status
        await db.purchases.update_one(
            {"paypal_order_id": order_id},
            {"$set": {"status": "paid"}}
        )
    return {"status": "received"}

# Contact Info
@api_router.get("/contact")
async def get_contact_info():
    return {
        "email": "bajwahomegoods@gmail.com",
        "phone": "724-272-8378",
        "address": "334 Green Fields Drive, Cranberry Township, PA 16066"
    }

# Contact Form - Send Email
@api_router.post("/contact/send")
async def send_contact_email(form: ContactForm):
    try:
        html_content = f"""
        <h2>New Contact Form Submission</h2>
        <p><strong>From:</strong> {form.name} ({form.email})</p>
        <p><strong>Subject:</strong> {form.subject}</p>
        <hr>
        <p><strong>Message:</strong></p>
        <p>{form.message}</p>
        <hr>
        <p style="color: #666; font-size: 12px;">This message was sent from SoniaBajwaArt.com contact form</p>
        """
        
        params = {
            "from": SENDER_EMAIL,
            "to": [CONTACT_EMAIL],
            "subject": f"Contact Form: {form.subject}",
            "html": html_content,
            "reply_to": form.email
        }
        
        await asyncio.to_thread(resend.Emails.send, params)
        return {"message": "Email sent successfully"}
    except Exception as e:
        logger.error(f"Failed to send contact email: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to send email: {str(e)}")

# Newsletter Routes
@api_router.post("/newsletter/subscribe", response_model=NewsletterSubscriber)
async def subscribe_newsletter(subscriber: NewsletterSubscribe):
    # Check if already subscribed
    existing = await db.newsletter.find_one({"email": subscriber.email.lower()}, {"_id": 0})
    if existing:
        raise HTTPException(status_code=400, detail="Email already subscribed")
    
    subscriber_obj = NewsletterSubscriber(email=subscriber.email.lower(), name=subscriber.name)
    doc = subscriber_obj.model_dump()
    doc['subscribed_at'] = doc['subscribed_at'].isoformat()
    await db.newsletter.insert_one(doc)
    return subscriber_obj

@api_router.get("/newsletter/subscribers", response_model=List[NewsletterSubscriber])
async def get_newsletter_subscribers(email: str = Depends(verify_token)):
    subscribers = await db.newsletter.find({}, {"_id": 0}).to_list(1000)
    for s in subscribers:
        if isinstance(s.get('subscribed_at'), str):
            s['subscribed_at'] = datetime.fromisoformat(s['subscribed_at'])
    return subscribers

@api_router.delete("/newsletter/unsubscribe")
async def unsubscribe_newsletter(email: str):
    result = await db.newsletter.delete_one({"email": email.lower()})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Email not found")
    return {"message": "Successfully unsubscribed"}

# Newsletter CSV Export
@api_router.get("/newsletter/export-csv")
async def export_newsletter_csv(email: str = Depends(verify_token)):
    subscribers = await db.newsletter.find({}, {"_id": 0}).to_list(1000)
    
    # Create CSV in memory
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Email', 'Name', 'Subscribed Date'])
    
    for sub in subscribers:
        subscribed_at = sub.get('subscribed_at', '')
        if isinstance(subscribed_at, str):
            try:
                subscribed_at = datetime.fromisoformat(subscribed_at).strftime('%Y-%m-%d %H:%M')
            except:
                pass
        writer.writerow([sub.get('email', ''), sub.get('name', ''), subscribed_at])
    
    csv_content = output.getvalue()
    output.close()
    
    return {
        "csv_content": csv_content,
        "filename": f"subscribers_{datetime.now(timezone.utc).strftime('%Y%m%d')}.csv",
        "count": len(subscribers)
    }

# Send Daily Newsletter Email with CSV
@api_router.post("/newsletter/send-daily-report")
async def send_daily_newsletter_report(email: str = Depends(verify_token)):
    try:
        subscribers = await db.newsletter.find({}, {"_id": 0}).to_list(1000)
        
        # Create CSV content
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['Email', 'Name', 'Subscribed Date'])
        
        for sub in subscribers:
            subscribed_at = sub.get('subscribed_at', '')
            if isinstance(subscribed_at, str):
                try:
                    subscribed_at = datetime.fromisoformat(subscribed_at).strftime('%Y-%m-%d %H:%M')
                except:
                    pass
            writer.writerow([sub.get('email', ''), sub.get('name', ''), subscribed_at])
        
        csv_content = output.getvalue()
        output.close()
        
        # Save CSV to file (appended copy)
        csv_filename = ROOT_DIR / 'subscribers_backup.csv'
        with open(csv_filename, 'w') as f:
            f.write(csv_content)
        
        # Send email with CSV attachment
        html_content = f"""
        <h2>Daily Newsletter Subscribers Report</h2>
        <p>Hello Sonia,</p>
        <p>Here is your daily newsletter subscribers report for <strong>{datetime.now(timezone.utc).strftime('%B %d, %Y')}</strong>.</p>
        <p><strong>Total Subscribers:</strong> {len(subscribers)}</p>
        <hr>
        <h3>Subscriber List:</h3>
        <table border="1" cellpadding="8" cellspacing="0" style="border-collapse: collapse;">
            <tr style="background-color: #f0f0f0;">
                <th>Email</th>
                <th>Name</th>
                <th>Subscribed Date</th>
            </tr>
            {''.join([f"<tr><td>{sub.get('email', '')}</td><td>{sub.get('name', '-')}</td><td>{sub.get('subscribed_at', '')[:10] if sub.get('subscribed_at') else '-'}</td></tr>" for sub in subscribers])}
        </table>
        <hr>
        <p style="color: #666; font-size: 12px;">This is an automated daily report from SoniaBajwaArt.com</p>
        """
        
        # Encode CSV for attachment
        import base64
        csv_base64 = base64.b64encode(csv_content.encode()).decode()
        
        params = {
            "from": SENDER_EMAIL,
            "to": [CONTACT_EMAIL],
            "subject": f"Daily Subscribers Report - {datetime.now(timezone.utc).strftime('%B %d, %Y')}",
            "html": html_content,
            "attachments": [
                {
                    "filename": f"subscribers_{datetime.now(timezone.utc).strftime('%Y%m%d')}.csv",
                    "content": csv_base64
                }
            ]
        }
        
        await asyncio.to_thread(resend.Emails.send, params)
        
        # Update last sent timestamp
        await db.admin_settings.update_one(
            {"key": "last_daily_report"},
            {"$set": {"value": datetime.now(timezone.utc).isoformat()}},
            upsert=True
        )
        
        return {"message": f"Daily report sent to {CONTACT_EMAIL}", "subscribers_count": len(subscribers)}
    except Exception as e:
        logger.error(f"Failed to send daily report: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to send report: {str(e)}")

# Reviews/Comments Routes
@api_router.post("/reviews", response_model=PaintingReview)
async def create_review(review: PaintingReviewCreate):
    # Verify painting exists
    painting = await db.paintings.find_one({"id": review.painting_id}, {"_id": 0})
    if not painting:
        raise HTTPException(status_code=404, detail="Painting not found")
    
    reviewer_name = review.reviewer_name if review.reviewer_name else "Anonymous"
    review_obj = PaintingReview(
        painting_id=review.painting_id,
        reviewer_name=reviewer_name,
        rating=review.rating,
        comment=review.comment
    )
    doc = review_obj.model_dump()
    doc['created_at'] = doc['created_at'].isoformat()
    await db.reviews.insert_one(doc)
    return review_obj

@api_router.get("/reviews/{painting_id}", response_model=List[PaintingReview])
async def get_painting_reviews(painting_id: str):
    reviews = await db.reviews.find({"painting_id": painting_id}, {"_id": 0}).sort("created_at", -1).to_list(100)
    for r in reviews:
        if isinstance(r.get('created_at'), str):
            r['created_at'] = datetime.fromisoformat(r['created_at'])
    return reviews

@api_router.get("/reviews/{painting_id}/stats")
async def get_painting_review_stats(painting_id: str):
    reviews = await db.reviews.find({"painting_id": painting_id}, {"_id": 0, "rating": 1}).to_list(1000)
    if not reviews:
        return {"average_rating": 0, "total_reviews": 0}
    
    total = len(reviews)
    avg = sum(r['rating'] for r in reviews) / total
    return {"average_rating": round(avg, 1), "total_reviews": total}

@api_router.delete("/reviews/{review_id}")
async def delete_review(review_id: str, email: str = Depends(verify_token)):
    result = await db.reviews.delete_one({"id": review_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Review not found")
    return {"message": "Review deleted"}

# Seed Data Route
@api_router.post("/seed")
async def seed_data():
    # Check if already seeded
    count = await db.paintings.count_documents({})
    if count > 0:
        return {"message": "Data already seeded", "count": count}
    
    seed_paintings = [
        {
            "id": str(uuid.uuid4()),
            "title": "Deer at Dawn",
            "description": "A serene scene of deer in the misty morning forest, capturing nature's peaceful moments with delicate brushwork.",
            "category": "Oil",
            "image_url": "https://customer-assets.emergentagent.com/job_047e5141-c1ba-4cde-bcac-dd2ce699e144/artifacts/lbzhyndc_Deers_oil_on_canvas.jpg",
            "price": 450.00,
            "is_available": True,
            "created_at": datetime.now(timezone.utc).isoformat()
        },
        {
            "id": str(uuid.uuid4()),
            "title": "The Golden Temple, 1833",
            "description": "A watercolor tribute to the majestic Golden Temple, depicting its historical beauty and spiritual significance.",
            "category": "Watercolor",
            "image_url": "https://customer-assets.emergentagent.com/job_047e5141-c1ba-4cde-bcac-dd2ce699e144/artifacts/kdt393og_GoldenTemple_WaterColor.jpg",
            "price": 550.00,
            "is_available": True,
            "created_at": datetime.now(timezone.utc).isoformat()
        },
        {
            "id": str(uuid.uuid4()),
            "title": "Birds of Paradise",
            "description": "Colorful parrots perched on tropical branches, celebrating the vibrant beauty of exotic birds.",
            "category": "Oil",
            "image_url": "https://customer-assets.emergentagent.com/job_047e5141-c1ba-4cde-bcac-dd2ce699e144/artifacts/j8akvbz6_parrots_oil_on_canvas.jpg",
            "price": 400.00,
            "is_available": True,
            "created_at": datetime.now(timezone.utc).isoformat()
        },
        {
            "id": str(uuid.uuid4()),
            "title": "The Singer",
            "description": "An expressive abstract portrait capturing the soul of music through bold colors and dynamic composition.",
            "category": "Acrylic",
            "image_url": "https://customer-assets.emergentagent.com/job_047e5141-c1ba-4cde-bcac-dd2ce699e144/artifacts/jdl11v5v_singer_oil_on_canvas.jpg",
            "price": 600.00,
            "is_available": True,
            "created_at": datetime.now(timezone.utc).isoformat()
        },
        {
            "id": str(uuid.uuid4()),
            "title": "Winter Forest",
            "description": "A detailed ink drawing of towering pine trees in winter, showcasing intricate linework and atmospheric depth.",
            "category": "Other",
            "image_url": "https://customer-assets.emergentagent.com/job_047e5141-c1ba-4cde-bcac-dd2ce699e144/artifacts/y2gwnqeu_winter_forest_ink_drawing.jpg",
            "price": 350.00,
            "is_available": True,
            "created_at": datetime.now(timezone.utc).isoformat()
        },
        {
            "id": str(uuid.uuid4()),
            "title": "Botanical Dreams",
            "description": "A mixed media piece combining watercolor washes with collage elements, creating a dreamy botanical garden scene.",
            "category": "Mixed Media",
            "image_url": "https://images.unsplash.com/photo-1579783902614-a3fb3927b6a5?auto=format&fit=crop&q=80&w=800",
            "price": 500.00,
            "is_available": True,
            "created_at": datetime.now(timezone.utc).isoformat()
        }
    ]
    
    await db.paintings.insert_many(seed_paintings)
    return {"message": "Data seeded successfully", "count": len(seed_paintings)}

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Background task for daily email
async def send_daily_report_task():
    """Background task that sends daily subscriber report"""
    while True:
        try:
            # Wait 24 hours
            await asyncio.sleep(24 * 60 * 60)  # 24 hours in seconds
            
            # Check if we should send (only if there are subscribers)
            subscribers = await db.newsletter.find({}, {"_id": 0}).to_list(1000)
            if not subscribers:
                logger.info("No subscribers to report")
                continue
            
            # Create CSV content
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(['Email', 'Name', 'Subscribed Date'])
            
            for sub in subscribers:
                subscribed_at = sub.get('subscribed_at', '')
                if isinstance(subscribed_at, str):
                    try:
                        subscribed_at = datetime.fromisoformat(subscribed_at).strftime('%Y-%m-%d %H:%M')
                    except:
                        pass
                writer.writerow([sub.get('email', ''), sub.get('name', ''), subscribed_at])
            
            csv_content = output.getvalue()
            output.close()
            
            # Save backup CSV
            csv_filename = ROOT_DIR / 'subscribers_backup.csv'
            with open(csv_filename, 'w') as f:
                f.write(csv_content)
            
            # Send email
            import base64
            csv_base64 = base64.b64encode(csv_content.encode()).decode()
            
            html_content = f"""
            <h2>Daily Newsletter Subscribers Report</h2>
            <p>Hello Sonia,</p>
            <p>Here is your daily newsletter subscribers report for <strong>{datetime.now(timezone.utc).strftime('%B %d, %Y')}</strong>.</p>
            <p><strong>Total Subscribers:</strong> {len(subscribers)}</p>
            <p style="color: #666; font-size: 12px;">This is an automated daily report from SoniaBajwaArt.com</p>
            """
            
            params = {
                "from": SENDER_EMAIL,
                "to": [CONTACT_EMAIL],
                "subject": f"Daily Subscribers Report - {datetime.now(timezone.utc).strftime('%B %d, %Y')}",
                "html": html_content,
                "attachments": [
                    {
                        "filename": f"subscribers_{datetime.now(timezone.utc).strftime('%Y%m%d')}.csv",
                        "content": csv_base64
                    }
                ]
            }
            
            await asyncio.to_thread(resend.Emails.send, params)
            logger.info(f"Daily report sent to {CONTACT_EMAIL} with {len(subscribers)} subscribers")
            
        except Exception as e:
            logger.error(f"Error in daily report task: {str(e)}")

@app.on_event("startup")
async def startup_event():
    # Start background task for daily reports
    asyncio.create_task(send_daily_report_task())
    logger.info("Daily report background task started")

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
