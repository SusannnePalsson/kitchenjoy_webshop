from typing import Optional, List
from pydantic import BaseModel #, EmailStr

# ---------- Auth ----------

class UserCreate(BaseModel):
    email: str
    password: str
    first_name: str
    last_name: str
    role: str = "customer"   # standardroll


class UserOut(BaseModel):
    user_id: int
    email: str
    role: str


class UserOut(BaseModel):
    user_id: int
    email: str
    role: str

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int
    email: str
    role: str

# ---------- Products & Campaigns ----------

class ProductOut(BaseModel):
    product_id: int
    name: str
    price: float
    stock_quantity: Optional[int] = None  # ⬅️ NYTT FÄLT


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    price: Optional[float] = None
    description: Optional[str] = None
    stock_quantity: Optional[int] = None  # ⬅️ NYTT FÄLT


class CampaignOut(BaseModel):
    campaign_id: int
    name: str
    discount_percentage: int


class CampaignUpdate(BaseModel):
    name: Optional[str] = None
    discount_percentage: Optional[int] = None


# ---------- Cart ----------

class CartItemCreate(BaseModel):
    product_id: int
    quantity: int


class CartItemOut(BaseModel):
    cart_item_id: int
    product_id: int
    product_name: str
    quantity: int
    unit_price: float


class CartOut(BaseModel):
    cart_id: int
    items: List[CartItemOut]
    total: float


# ---------- Orders ----------

class OrderOut(BaseModel):
    transaction_id: int
    order_date: str
    total_amount: float
    payment_method: Optional[str] = None
    order_status: Optional[str] = None


class OrderLineOut(BaseModel):
    product_id: int
    product_name: str
    quantity: int
    price_at_purchase: float
    total_price: float


class OrderWithLinesOut(BaseModel):
    transaction_id: int
    order_date: str
    total_amount: float
    payment_method: Optional[str] = None
    order_status: Optional[str] = None
    lines: List[OrderLineOut]


# ... Admin ...

class AdminProductOut(BaseModel):
    id: Optional[int] = None      # ProductID i databasen
    name: str                     # Name
    description: str              # Description
    price: float                  # Price
    stock_quantity: int           # StockQuantity
    image_url: Optional[str] = None
    category: Optional[str] = None

class AdminProductUpdate(BaseModel):
    price: float
    stock_quantity: int


class AdminCustomerOut(BaseModel):
    customer_id: int              # CustomerID
    first_name: str               # FirstName
    last_name: str                # LastName
    email: str                    # Email
    phone: Optional[str] = None   # Phone
    address: Optional[str] = None # Address


class AdminOrderOut(BaseModel):
    order_id: int                 # o.OrderID
    customer_id: int              # o.CustomerID
    total_amount: float           # o.TotalAmount
    status: str                   # o.Status
    created_at: str               # o.CreatedAt
    customer_first_name: str      # c.FirstName
    customer_last_name: str       # c.LastName


class UserAdminOut(BaseModel):
    user_id: int
    email: str
    role: str
    customer_id: Optional[int] = None
    created_at: str


class UserRoleUpdate(BaseModel):
    role: str


class UserLinkCustomer(BaseModel):
    customer_id: int


class AdminCustomerCreate(BaseModel):
    first_name: str
    last_name: str
    email: str
    password: str
    create_user: bool = True
    role: str = "customer"


class CustomerOut(BaseModel):
    customer_id: int
    first_name: str
    last_name: str
    email: str


class AdminCustomerWithUserOut(BaseModel):
    customer: CustomerOut
    user: Optional[UserOut] = None

class OrderItemDetailOut(BaseModel):
    id: int
    product_id: int
    product_name: str
    quantity: int
    unit_price: float


class OrderHeaderOut(BaseModel):
    order_id: int
    customer_id: int
    total_amount: float
    status: str
    created_at: str  # kan göras till datetime senare 


class OrderDetailOut(BaseModel):
    order: OrderHeaderOut
    items: list[OrderItemDetailOut]

# ---------- Campaigns (MarketingCampaigns) ----------

class CampaignOut(BaseModel):
    campaign_id: int
    name: str
    discount_percentage: float
    category_id: Optional[int] = None
    start_date: str
    end_date: str


class CampaignUpdate(BaseModel):
    name: Optional[str] = None
    discount_percentage: Optional[float] = None
    # Du kan vid behov lägga till:
    # category_id: Optional[int] = None
    # start_date: Optional[str] = None
    # end_date: Optional[str] = None
