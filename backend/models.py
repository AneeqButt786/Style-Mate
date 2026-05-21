"""All Pydantic models for StyleMate API."""
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, EmailStr, ConfigDict


# ---------- Auth ----------
class RegisterIn(BaseModel):
    email: EmailStr
    password: str
    name: str


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: str
    email: str
    name: str
    role: str


class AuthOut(BaseModel):
    token: str
    user: UserOut


# ---------- Products ----------
class Product(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    name: str
    description: str
    price: float
    category: str
    gender: str
    brand: str
    color: str
    sizes: List[str]
    images: List[str]
    tags: List[str]
    stock: int
    featured: bool = False
    created_at: Optional[str] = None


# ---------- Cart ----------
class CartIn(BaseModel):
    product_id: str
    size: str
    qty: int = 1


class CartItemOut(BaseModel):
    id: str
    product_id: str
    size: str
    qty: int
    product: Optional[Product] = None


# ---------- Wishlist ----------
class WishlistIn(BaseModel):
    product_id: str


class WishlistItemOut(BaseModel):
    id: str
    product_id: str
    product: Optional[Product] = None


# ---------- Orders ----------
class OrderItemIn(BaseModel):
    product_id: str
    size: str
    qty: int


class OrderIn(BaseModel):
    items: List[OrderItemIn]
    address: str
    full_name: str


class OrderOut(BaseModel):
    id: str
    items: List[Dict[str, Any]]
    total: float
    status: str
    address: str
    full_name: str
    created_at: str


# ---------- Assistant ----------
class ChatIn(BaseModel):
    session_id: Optional[str] = None
    message: str


class ChatOut(BaseModel):
    session_id: str
    reply: str


# ---------- Try-On ----------
class TryOnIn(BaseModel):
    product_id: str
    user_image_base64: str


class TryOnOut(BaseModel):
    id: str
    result_image_base64: str
    product_id: str
    created_at: str


# ---------- Reviews ----------
class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = ""


class ReviewOut(BaseModel):
    id: str
    product_id: str
    user_id: str
    user_name: str
    rating: int
    comment: str
    created_at: str


# ---------- Image Search ----------
class ImageSearchIn(BaseModel):
    image_base64: str


# ---------- Admin ----------
class AdminProductIn(BaseModel):
    name: str
    description: str
    price: float = Field(ge=0)
    category: str
    gender: str
    brand: str
    color: str
    sizes: List[str]
    images: List[str]
    tags: List[str]
    stock: int = Field(ge=0)
    featured: bool = False


class OrderStatusIn(BaseModel):
    status: str


class UserRoleIn(BaseModel):
    role: str


# ---------- Payments ----------
class PaymentCheckoutIn(BaseModel):
    items: List[OrderItemIn]
    full_name: str
    address: str
    origin_url: str


class PaymentCheckoutOut(BaseModel):
    url: str
    session_id: str


class PaymentStatusOut(BaseModel):
    status: str
    payment_status: str
    amount_total: float
    currency: str
    order_id: Optional[str] = None


# ---------- Outfits ----------
class OutfitDeckItem(BaseModel):
    outfit_id: str
    item_ids: List[str]
    items: List[Product]


class OutfitRateIn(BaseModel):
    item_ids: List[str]
    action: str


VALID_ORDER_STATUSES = {"confirmed", "processing", "shipped", "delivered", "cancelled"}
