from fastapi import FastAPI, HTTPException, Depends, status, Response, Request, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles

from .db import get_conn
from .schemas import (
    ProductOut,
    CartItemCreate,
    CartItemOut,
    OrderOut,
    OrderWithLinesOut,
    UserOut,
    AdminProductOut,
    AdminCustomerOut,
    AdminOrderOut,
    AdminCustomerWithUserOut,
    UserCreate,
    OrderDetailOut,
    UserRoleUpdate,
    UserLinkCustomer,
    AdminCustomerCreate,
    AdminProductUpdate,
    CampaignOut,
    CampaignUpdate,
)

from .auth import hash_password, verify_password, create_access_token, decode_token

ALLOWED_ROLES = {"admin", "customer", "staff"}

app = FastAPI()

# CORS – låt frontend (localhost) prata med backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # för enkelhet i kursprojektet
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Servera statiska filer för frontend
app.mount("/frontend", StaticFiles(directory="frontend", html=True), name="frontend")

# OAuth2 "password flow" – används av /auth/login
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)


# --------------------------------------------------------------------
# Hjälpfunktioner för att hämta användare från databasen
# --------------------------------------------------------------------
def get_user_by_email(conn, email: str):
    cur = conn.cursor()
    cur.execute(
        """
        SELECT
            UserID,
            Email,
            PasswordHash,
            Role,
            CustomerID
        FROM Users
        WHERE Email = ?
        """,
        (email,),
    )
    return cur.fetchone()


def get_user_by_id(conn, user_id: int):
    cur = conn.cursor()
    cur.execute(
        """
        SELECT
            UserID,
            Email,
            PasswordHash,
            Role,
            CustomerID
        FROM Users
        WHERE UserID = ?
        """,
        (user_id,),
    )
    return cur.fetchone()


# --------------------------------------------------------------------
# Dependency: nuvarande användare från JWT (header eller cookie)
# --------------------------------------------------------------------
async def get_current_user(
    request: Request,
    token: str = Depends(oauth2_scheme),
):
    """
    Hämta nuvarande användare:
    1) Försök läsa "Authorization: Bearer <token>" via OAuth2
    2) Om ingen header-token finns, prova cookie "access_token"
    """
    cookie_token = request.cookies.get("access_token")
    if cookie_token:
        token = cookie_token

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )

    payload = decode_token(token)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )

    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )

    with get_conn() as conn:
        row = get_user_by_id(conn, user_id)

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    return row


def require_admin(current_user=Depends(get_current_user)):
    if current_user["Role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return current_user


# --------------------------------------------------------------------
# Bas-endpoint
# --------------------------------------------------------------------
@app.get("/")
def root():
    return {"message": "KitchenJoy API running"}


# --------------------------------------------------------------------
# Auth-endpoints
# --------------------------------------------------------------------
@app.post("/auth/login")
def login(
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
):
    """
    Inloggning med användarnamn (email) + lösenord.
    Letar i Users-tabellen (där lösenhashen ligger).
    """
    with get_conn() as conn:
        row = get_user_by_email(conn, form_data.username)

    if row is None or not verify_password(form_data.password, row["PasswordHash"]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect username or password",
        )

    # Skapa JWT
    access_token = create_access_token(data={"sub": str(row["UserID"])})

    # Sätt även som cookie för /docs osv om det behövs
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        samesite="lax",
        path="/",
    )

    # skicka med user-info till frontend
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user_id": row["UserID"],
        "email": row["Email"],
        "role": row["Role"],
    }


@app.get("/auth/me", response_model=UserOut)
def read_auth_me(current_user=Depends(get_current_user)):
    """
    Returnera enkel info om nuvarande användare.
    """
    return {
        "user_id": current_user["UserID"],
        "email": current_user["Email"],
        "role": current_user["Role"],
    }


@app.post("/auth/register", response_model=UserOut)
def register_user(payload: UserCreate):
    """
    Registrera en ny kund + användare.
    Skapar både Customers- och Users-rad och kopplar ihop dem.
    """
    if payload.role not in ALLOWED_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid role",
        )

    with get_conn() as conn:
        cur = conn.cursor()

        # Finns redan user med denna email?
        cur.execute("SELECT 1 FROM Users WHERE Email = ?", (payload.email,))
        if cur.fetchone():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered",
            )

        # Skapa kund
        cur.execute(
            """
            INSERT INTO Customers (FirstName, LastName, Email, JoinDate)
            VALUES (?, ?, ?, datetime('now'))
            """,
            (
                payload.first_name,
                payload.last_name,
                payload.email,
            ),
        )


        customer_id = cur.lastrowid

        # Skapa user kopplad till kunden
        hashed_pw = hash_password(payload.password)
        cur.execute(
            """
            INSERT INTO Users (Email, PasswordHash, Role, CustomerID)
            VALUES (?, ?, ?, ?)
            """,
            (payload.email, hashed_pw, payload.role, customer_id),
        )
        user_id = cur.lastrowid

        conn.commit()

        return {
            "user_id": user_id,
            "email": payload.email,
            "role": payload.role,
        }


# --------------------------------------------------------------------
# Produkt-endpoints (publika)
# --------------------------------------------------------------------
@app.get("/products", response_model=list[ProductOut])
def list_products():
    """
    Lista produkter med ev. kampanjrabatt applicerad baserat på MarketingCampaigns.
    Antagande:
    - MarketingCampaigns.CategoryID pekar på ProductCategories.CategoryID
    - Kampanjen är aktiv om dagens datum ligger mellan StartDate och EndDate (inklusive).
    - Om flera kampanjer gäller för samma kategori används högsta DiscountPercentage.
    """
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT
                p.ProductID AS product_id,
                p.ProductName AS name,
                ROUND(
                    p.Price * (1 - IFNULL(MAX(mc.DiscountPercentage), 0) / 100.0),
                    2
                ) AS price,
                p.StockQuantity AS stock_quantity
            FROM Products p
            LEFT JOIN ProductCategories pc
                ON p.CategoryID = pc.CategoryID
            LEFT JOIN MarketingCampaigns mc
                ON mc.CategoryID = p.CategoryID
               AND date('now') BETWEEN date(mc.StartDate) AND date(mc.EndDate)
            GROUP BY
                p.ProductID,
                p.ProductName,
                p.Price,
                p.StockQuantity
            """
        )
        rows = cur.fetchall()

    return [dict(row) for row in rows]



@app.get("/products/{product_id}", response_model=ProductOut)
def get_product(product_id: int):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT
                ProductID      AS product_id,
                ProductName    AS name,
                Price          AS price,
                StockQuantity  AS stock_quantity
            FROM Products
            WHERE ProductID = ?
            """,
            (product_id,),
        )
        row = cur.fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Product not found")

    return dict(row)


# --------------------------------------------------------------------
# Kund-korg & order-endpoints (kräver inloggning)
# --------------------------------------------------------------------
@app.get("/cart", response_model=list[CartItemOut])
def get_cart(current_user=Depends(get_current_user)):
    with get_conn() as conn:
        cur = conn.cursor()

        user_id = current_user["UserID"]

        # Hitta ev. öppen kundvagn
        cur.execute(
            "SELECT CartID FROM Carts WHERE UserID = ? AND Status = 'open'",
            (user_id,),
        )
        row = cur.fetchone()
        if not row:
            # Ingen kundvagn ännu
            return []
        cart_id = row["CartID"]

        # Hämta rader i kundvagnen
        cur.execute(
            """
            SELECT
                ci.CartItemID AS cart_item_id,
                ci.ProductID  AS product_id,
                p.ProductName AS product_name,
                ci.Quantity   AS quantity,
                ci.UnitPrice  AS unit_price
            FROM CartItems ci
            JOIN Products p ON ci.ProductID = p.ProductID
            WHERE ci.CartID = ?
            """,
            (cart_id,),
        )
        rows = cur.fetchall()

    return [dict(row) for row in rows]



@app.post("/cart/items", response_model=CartItemOut)
def add_to_cart(item: CartItemCreate, current_user=Depends(get_current_user)):
    with get_conn() as conn:
        cur = conn.cursor()

        user_id = current_user["UserID"]

        # Hämta eller skapa öppen kundvagn
        cur.execute(
            "SELECT CartID FROM Carts WHERE UserID = ? AND Status = 'open'",
            (user_id,),
        )
        row = cur.fetchone()
        if row:
            cart_id = row["CartID"]
        else:
            cur.execute(
                "INSERT INTO Carts (UserID, Status) VALUES (?, 'open')",
                (user_id,),
            )
            cart_id = cur.lastrowid

        # Hämta produktens pris (för UnitPrice)
        cur.execute(
            "SELECT Price FROM Products WHERE ProductID = ?",
            (item.product_id,),
        )
        prod = cur.fetchone()
        if not prod:
            raise HTTPException(status_code=404, detail="Product not found")
        unit_price = prod["Price"]

        # Finns redan raden?
        cur.execute(
            """
            SELECT CartItemID, Quantity
            FROM CartItems
            WHERE CartID = ? AND ProductID = ?
            """,
            (cart_id, item.product_id),
        )
        existing = cur.fetchone()

        if existing:
            new_qty = existing["Quantity"] + item.quantity
            cur.execute(
                "UPDATE CartItems SET Quantity = ? WHERE CartItemID = ?",
                (new_qty, existing["CartItemID"]),
            )
            cart_item_id = existing["CartItemID"]
        else:
            cur.execute(
                """
                INSERT INTO CartItems (CartID, ProductID, Quantity, UnitPrice)
                VALUES (?, ?, ?, ?)
                """,
                (cart_id, item.product_id, item.quantity, unit_price),
            )
            cart_item_id = cur.lastrowid

        conn.commit()

        # Returnera full rad
        cur.execute(
            """
            SELECT
                ci.CartItemID AS cart_item_id,
                ci.ProductID  AS product_id,
                p.ProductName AS product_name,
                ci.Quantity   AS quantity,
                ci.UnitPrice  AS unit_price
            FROM CartItems ci
            JOIN Products p ON ci.ProductID = p.ProductID
            WHERE ci.CartItemID = ?
            """,
            (cart_item_id,),
        )
        row = cur.fetchone()

    return dict(row)


@app.post("/cart/checkout", response_model=OrderOut)
def checkout(current_user=Depends(get_current_user)):
    with get_conn() as conn:
        cur = conn.cursor()

        user_id = current_user["UserID"]

        # Hämta kopplad kund
        cur.execute(
            "SELECT CustomerID FROM Users WHERE UserID = ?",
            (user_id,),
        )
        cust = cur.fetchone()
        if not cust or cust["CustomerID"] is None:
            raise HTTPException(status_code=404, detail="Customer not found")
        customer_id = cust["CustomerID"]

        # Hämta öppen kundvagn
        cur.execute(
            "SELECT CartID FROM Carts WHERE UserID = ? AND Status = 'open'",
            (user_id,),
        )
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=400, detail="Cart is empty")
        cart_id = row["CartID"]

        # Hämta rader i kundvagnen
        cur.execute(
            """
            SELECT
                ProductID,
                Quantity,
                UnitPrice
            FROM CartItems
            WHERE CartID = ?
            """,
            (cart_id,),
        )
        items = cur.fetchall()
        if not items:
            raise HTTPException(status_code=400, detail="Cart is empty")

        # Beräkna totalsumma
        total = sum(r["Quantity"] * r["UnitPrice"] for r in items)

        # Försök hämta ett standard-betalsätt (första raden)
        cur.execute(
            "SELECT PaymentMethodID FROM PaymentMethods ORDER BY PaymentMethodID LIMIT 1"
        )
        pm_row = cur.fetchone()
        payment_method_id = pm_row["PaymentMethodID"] if pm_row else None

        # Försök hämta en standard-orderstatus (första raden)
        cur.execute(
            "SELECT OrderStatusID FROM OrderStatuses ORDER BY OrderStatusID LIMIT 1"
        )
        os_row = cur.fetchone()
        order_status_id = os_row["OrderStatusID"] if os_row else None

        # Skapa transaction i Transactions-tabellen
        cur.execute(
            """
            INSERT INTO Transactions
                (StoreID, CustomerID, TransactionDate, TotalAmount, PaymentMethodID, OrderStatusID)
            VALUES (?, ?, datetime('now'), ?, ?, ?)
            """,
            (None, customer_id, total, payment_method_id, order_status_id),
        )
        transaction_id = cur.lastrowid

        # Skapa rader i TransactionDetails
        for r in items:
            cur.execute(
                """
                INSERT INTO TransactionDetails
                    (TransactionID, ProductID, CampaignID, Quantity, TotalPrice, PriceAtPurchase)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    transaction_id,
                    r["ProductID"],
                    None,
                    r["Quantity"],
                    r["Quantity"] * r["UnitPrice"],
                    r["UnitPrice"],
                ),
            )

        # Töm kundvagn och markera som utcheckad
        cur.execute("DELETE FROM CartItems WHERE CartID = ?", (cart_id,))
        cur.execute(
            "UPDATE Carts SET Status = 'checked_out', UpdatedAt = datetime('now') WHERE CartID = ?",
            (cart_id,),
        )

        # Läs tillbaka transaktionen i det format som OrderOut och frontend förväntar sig
        cur.execute(
            """
            SELECT
                t.TransactionID   AS transaction_id,
                t.TransactionDate AS order_date,
                t.TotalAmount     AS total_amount,
                COALESCE(pm.Name,  'Ej angivet') AS payment_method,
                COALESCE(os.Label, 'Ej angiven') AS order_status
            FROM Transactions t
            LEFT JOIN PaymentMethods pm
                ON t.PaymentMethodID = pm.PaymentMethodID
            LEFT JOIN OrderStatuses os
                ON t.OrderStatusID = os.OrderStatusID
            WHERE t.TransactionID = ?
            """,
            (transaction_id,),
        )
        order = cur.fetchone()

        conn.commit()

    return dict(order)


@app.delete("/cart/items/{cart_item_id}")
def remove_from_cart(cart_item_id: int, current_user=Depends(get_current_user)):
    with get_conn() as conn:
        cur = conn.cursor()

        # säkerställ att raden finns och tillhör användaren
        cur.execute(
            """
            SELECT ci.CartID
            FROM CartItems ci
            JOIN Carts c ON ci.CartID = c.CartID
            WHERE ci.CartItemID = ? AND c.UserID = ?
            """,
            (cart_item_id, current_user["UserID"]),
        )
        row = cur.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Cart item not found")

        cur.execute("DELETE FROM CartItems WHERE CartItemID = ?", (cart_item_id,))
        conn.commit()

    return {"ok": True}

@app.patch("/cart/items/{cart_item_id}")
def update_cart_item_quantity(
    cart_item_id: int,
    payload: dict = Body(...),
    current_user=Depends(get_current_user),
):
    """
    Uppdatera antal (Quantity) för en rad i kundvagnen.
    Om quantity <= 0 tas raden bort.
    """
    new_qty = payload.get("quantity")
    if new_qty is None:
        raise HTTPException(status_code=400, detail="quantity is required")

    try:
        new_qty = int(new_qty)
    except ValueError:
        raise HTTPException(status_code=400, detail="quantity must be an integer")

    with get_conn() as conn:
        cur = conn.cursor()

        # Säkerställ att raden finns och tillhör nuvarande user
        cur.execute(
            """
            SELECT ci.CartID, ci.Quantity
            FROM CartItems ci
            JOIN Carts c ON ci.CartID = c.CartID
            WHERE ci.CartItemID = ? AND c.UserID = ?
            """,
            (cart_item_id, current_user["UserID"]),
        )
        row = cur.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Cart item not found")

        if new_qty <= 0:
            cur.execute("DELETE FROM CartItems WHERE CartItemID = ?", (cart_item_id,))
            conn.commit()
            return {"ok": True, "deleted": True}

        cur.execute(
            "UPDATE CartItems SET Quantity = ? WHERE CartItemID = ?",
            (new_qty, cart_item_id),
        )
        conn.commit()

    return {"ok": True, "deleted": False, "quantity": new_qty}


@app.get("/me/orders", response_model=list[OrderOut])
def my_orders(current_user=Depends(get_current_user)):
    with get_conn() as conn:
        cur = conn.cursor()

        # Hämta kund-id
        cur.execute(
            "SELECT CustomerID FROM Users WHERE UserID = ?",
            (current_user["UserID"],),
        )
        cust = cur.fetchone()
        if not cust or cust["CustomerID"] is None:
            raise HTTPException(status_code=404, detail="Customer not found")
        customer_id = cust["CustomerID"]

        # Hämta alla transactions för kunden
        cur.execute(
            """
            SELECT
                t.TransactionID   AS transaction_id,
                t.TransactionDate AS order_date,
                t.TotalAmount     AS total_amount,
                COALESCE(pm.Name,  'Ej angivet') AS payment_method,
                COALESCE(os.Label, 'Ej angiven') AS order_status
            FROM Transactions t
            LEFT JOIN PaymentMethods pm
                ON t.PaymentMethodID = pm.PaymentMethodID
            LEFT JOIN OrderStatuses os
                ON t.OrderStatusID = os.OrderStatusID
            WHERE t.CustomerID = ?
            ORDER BY t.TransactionDate DESC
            """,
            (customer_id,),
        )
        rows = cur.fetchall()

    return [dict(row) for row in rows]



@app.get("/me/orders/{transaction_id}", response_model=OrderWithLinesOut)
def my_order_detail(transaction_id: int, current_user=Depends(get_current_user)):
    with get_conn() as conn:
        cur = conn.cursor()

        # Hämta kund-id
        cur.execute(
            "SELECT CustomerID FROM Users WHERE UserID = ?",
            (current_user["UserID"],),
        )
        cust = cur.fetchone()
        if not cust or cust["CustomerID"] is None:
            raise HTTPException(status_code=404, detail="Customer not found")
        customer_id = cust["CustomerID"]

        # Hämta transaction-header och säkerställ att den tillhör kunden
        cur.execute(
            """
            SELECT
                t.TransactionID   AS transaction_id,
                t.TransactionDate AS order_date,
                t.TotalAmount     AS total_amount,
                COALESCE(pm.Name,  'Ej angivet') AS payment_method,
                COALESCE(os.Label, 'Ej angiven') AS order_status
            FROM Transactions t
            LEFT JOIN PaymentMethods pm
                ON t.PaymentMethodID = pm.PaymentMethodID
            LEFT JOIN OrderStatuses os
                ON t.OrderStatusID = os.OrderStatusID
            WHERE t.TransactionID = ? AND t.CustomerID = ?
            """,
            (transaction_id, customer_id),
        )
        header = cur.fetchone()
        if not header:
            raise HTTPException(status_code=404, detail="Order not found")

        # Hämta rader (TransactionDetails)
        cur.execute(
            """
            SELECT
                td.ProductID       AS product_id,
                p.ProductName      AS product_name,
                td.Quantity        AS quantity,
                td.PriceAtPurchase AS price_at_purchase,
                td.TotalPrice      AS total_price
            FROM TransactionDetails td
            JOIN Products p ON p.ProductID = td.ProductID
            WHERE td.TransactionID = ?
            """,
            (transaction_id,),
        )
        lines = cur.fetchall()

    data = dict(header)
    data["lines"] = [dict(row) for row in lines]
    return data



# --------------------------------------------------------------------
# Admin-endpoints
# --------------------------------------------------------------------
# --------------------------------------------------------------------
# Admin-endpoints
# --------------------------------------------------------------------

@app.get("/admin/products", response_model=list[AdminProductOut])
def admin_list_products(current_user=Depends(require_admin)):
    """
    Lista alla produkter i formatet som adminpanelen förväntar sig.
    """
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT
                p.ProductID     AS id,
                p.ProductName   AS name,
                p.Description   AS description,
                p.Price         AS price,
                p.StockQuantity AS stock_quantity,
                NULL            AS image_url,
                pc.CategoryName AS category
            FROM Products p
            LEFT JOIN ProductCategories pc ON p.CategoryID = pc.CategoryID
            ORDER BY p.ProductID
            """
        )
        rows = cur.fetchall()

    return [dict(row) for row in rows]


@app.post("/admin/products", response_model=AdminProductOut)
def admin_create_product(
    product: AdminProductOut,
    current_user=Depends(require_admin),
):
    """
    Skapa en ny produkt.
    """
    with get_conn() as conn:
        cur = conn.cursor()

        category_id = 1  # standardkategori – kan ändras senare vid behov

        cur.execute(
            """
            INSERT INTO Products (CategoryID, ProductName, Description, Price, StockQuantity)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                category_id,
                product.name,
                product.description,
                product.price,
                product.stock_quantity,
            ),
        )
        product_id = cur.lastrowid

        # Hämta tillbaka med samma alias som AdminProductOut
        cur.execute(
            """
            SELECT
                p.ProductID     AS id,
                p.ProductName   AS name,
                p.Description   AS description,
                p.Price         AS price,
                p.StockQuantity AS stock_quantity,
                NULL            AS image_url,
                pc.CategoryName AS category
            FROM Products p
            LEFT JOIN ProductCategories pc ON p.CategoryID = pc.CategoryID
            WHERE p.ProductID = ?
            """,
            (product_id,),
        )
        row = cur.fetchone()

    return dict(row)


@app.patch("/admin/products/{product_id}", response_model=AdminProductOut)
def admin_update_product(
    product_id: int,
    payload: AdminProductUpdate,
    current_user=Depends(require_admin),
):
    """
    Uppdatera pris och lager för en produkt.
    """
    with get_conn() as conn:
        cur = conn.cursor()

        # Kontrollera att produkten finns
        cur.execute("SELECT 1 FROM Products WHERE ProductID = ?", (product_id,))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="Product not found")

        # Uppdatera
        cur.execute(
            """
            UPDATE Products
            SET Price = ?, StockQuantity = ?
            WHERE ProductID = ?
            """,
            (payload.price, payload.stock_quantity, product_id),
        )
        conn.commit()

        # Läs tillbaka i samma format som listan
        cur.execute(
            """
            SELECT
                p.ProductID     AS id,
                p.ProductName   AS name,
                p.Description   AS description,
                p.Price         AS price,
                p.StockQuantity AS stock_quantity,
                NULL            AS image_url,
                pc.CategoryName AS category
            FROM Products p
            LEFT JOIN ProductCategories pc ON p.CategoryID = pc.CategoryID
            WHERE p.ProductID = ?
            """,
            (product_id,),
        )
        row = cur.fetchone()

    return dict(row)


@app.get("/admin/users")
def admin_list_users(current_user=Depends(require_admin)):
    """
    Returnerar alla Users + ev. kopplade Customers
    i det format som admin-vyn förväntar sig.
    """
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT
                u.UserID     AS user_id,
                u.Email      AS email,
                u.CreatedAt  AS created_at,
                u.Role       AS role,
                c.CustomerID AS customer_id,
                c.FirstName  AS customer_first_name,
                c.LastName   AS customer_last_name
            FROM Users u
            LEFT JOIN Customers c ON u.CustomerID = c.CustomerID
            ORDER BY u.UserID
            """
        )
        rows = cur.fetchall()

    return [dict(row) for row in rows]


@app.get("/admin/orders", response_model=list[AdminOrderOut])
def admin_list_orders(current_user=Depends(require_admin)):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT
                o.OrderID     AS order_id,
                o.CustomerID  AS customer_id,
                o.TotalAmount AS total_amount,
                o.Status      AS status,
                o.CreatedAt   AS created_at,
                c.FirstName   AS customer_first_name,
                c.LastName    AS customer_last_name
            FROM Orders o
            JOIN Customers c ON o.CustomerID = c.CustomerID
            ORDER BY o.CreatedAt DESC
            """
        )
        rows = cur.fetchall()

    return [dict(row) for row in rows]


@app.patch("/admin/users/{user_id}/role")
def admin_update_user_role(
    user_id: int,
    payload: UserRoleUpdate,
    current_user=Depends(require_admin),
):
    """
    Uppdatera rollen för en user (admin/customer/staff).
    Frontend använder inte svaret – bara 200/400.
    """
    new_role = payload.role

    if new_role not in ALLOWED_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid role",
        )

    with get_conn() as conn:
        cur = conn.cursor()

        cur.execute("SELECT 1 FROM Users WHERE UserID = ?", (user_id,))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="User not found")

        cur.execute(
            "UPDATE Users SET Role = ? WHERE UserID = ?",
            (new_role, user_id),
        )
        conn.commit()

    return {"ok": True}


@app.patch("/admin/users/{user_id}/link_customer", response_model=AdminCustomerWithUserOut)
def admin_link_user_customer(
    user_id: int,
    payload: UserLinkCustomer,
    current_user=Depends(require_admin),
):
    """
    Koppla ihop en user med en befintlig kund (CustomerID).
    """
    with get_conn() as conn:
        cur = conn.cursor()

        # Verifiera att kunden finns
        cur.execute("SELECT * FROM Customers WHERE CustomerID = ?", (payload.customer_id,))
        customer_row = cur.fetchone()
        if not customer_row:
            raise HTTPException(status_code=404, detail="Customer not found")

        # Verifiera att användaren finns
        cur.execute("SELECT * FROM Users WHERE UserID = ?", (user_id,))
        user_row = cur.fetchone()
        if not user_row:
            raise HTTPException(status_code=404, detail="User not found")

        # Uppdatera kopplingen
        cur.execute(
            "UPDATE Users SET CustomerID = ? WHERE UserID = ?",
            (payload.customer_id, user_id),
        )
        conn.commit()

        # Läs tillbaka i samma format som AdminCustomerWithUserOut
        cur.execute(
            """
            SELECT
                u.UserID      AS user_id,
                u.Email       AS email,
                u.Role        AS role,
                c.CustomerID  AS customer_id,
                c.FirstName   AS first_name,
                c.LastName    AS last_name,
                NULL          AS phone,
                NULL          AS address
            FROM Users u
            JOIN Customers c ON u.CustomerID = c.CustomerID
            WHERE u.UserID = ?
            """,
            (user_id,),
        )

        result = cur.fetchone()

    return dict(result)


@app.post("/admin/customers", response_model=AdminCustomerWithUserOut)
def admin_create_customer(
    payload: AdminCustomerCreate,
    current_user=Depends(require_admin),
):
    """
    Skapa ny kund + tillhörande user-konto.
    En kund i systemet ska alltid ha en kopplad User.
    """

    # Bestäm roll – defaulta till "customer" om inget skickas
    role = payload.role or "customer"
    if role not in ALLOWED_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid role",
        )

    # Vi kräver alltid lösenord när admin skapar kund
    if not payload.password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password is required",
        )

    with get_conn() as conn:
        cur = conn.cursor()

        # Kolla om det redan finns kund/user med denna e-post
        cur.execute("SELECT 1 FROM Customers WHERE Email = ?", (payload.email,))
        if cur.fetchone():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Customer with this email already exists",
            )

        cur.execute("SELECT 1 FROM Users WHERE Email = ?", (payload.email,))
        if cur.fetchone():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User with this email already exists",
            )

        # Skapa kund – JoinDate måste sättas pga NOT NULL
        cur.execute(
            """
            INSERT INTO Customers (FirstName, LastName, Email, JoinDate)
            VALUES (?, ?, ?, datetime('now'))
            """,
            (
                payload.first_name,
                payload.last_name,
                payload.email,
            ),
        )
        customer_id = cur.lastrowid

        # Skapa user kopplad till kunden
        hashed_pw = hash_password(payload.password)
        cur.execute(
            """
            INSERT INTO Users (CustomerID, Email, PasswordHash, Role)
            VALUES (?, ?, ?, ?)
            """,
            (customer_id, payload.email, hashed_pw, role),
        )
        user_id = cur.lastrowid

        conn.commit()

    customer_out = {
        "customer_id": customer_id,
        "first_name": payload.first_name,
        "last_name": payload.last_name,
        "email": payload.email,
    }

    user_out = {
        "user_id": user_id,
        "email": payload.email,
        "role": role,
    }

    return {
        "customer": customer_out,
        "user": user_out,
    }


# --------------------------------------------------------------------
# Admin – kampanjer (MarketingCampaigns)
# --------------------------------------------------------------------

@app.get("/admin/campaigns", response_model=list[CampaignOut])
def admin_list_campaigns(current_user=Depends(require_admin)):
    with get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT
                CampaignID         AS campaign_id,
                CampaignName       AS name,
                CategoryID         AS category_id,
                DiscountPercentage AS discount_percentage,
                StartDate          AS start_date,
                EndDate            AS end_date
            FROM MarketingCampaigns
            ORDER BY CampaignID
            """
        )
        rows = cur.fetchall()
    return [dict(row) for row in rows]


@app.patch("/admin/campaigns/{campaign_id}", response_model=CampaignOut)
def admin_update_campaign(
    campaign_id: int,
    payload: CampaignUpdate,
    current_user=Depends(require_admin),
):
    with get_conn() as conn:
        cur = conn.cursor()

        # Finns kampanjen?
        cur.execute(
            """
            SELECT
                CampaignID         AS campaign_id,
                CampaignName       AS name,
                CategoryID         AS category_id,
                DiscountPercentage AS discount_percentage,
                StartDate          AS start_date,
                EndDate            AS end_date
            FROM MarketingCampaigns
            WHERE CampaignID = ?
            """,
            (campaign_id,),
        )
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Campaign not found")

        # Frontend skickar alltid name + discount_percentage,
        # så vi kan göra en enkel update:
        name = payload.name if payload.name is not None else row["name"]
        disc = (
            payload.discount_percentage
            if payload.discount_percentage is not None
            else row["discount_percentage"]
        )

        cur.execute(
            """
            UPDATE MarketingCampaigns
            SET CampaignName = ?, DiscountPercentage = ?
            WHERE CampaignID = ?
            """,
            (name, disc, campaign_id),
        )
        conn.commit()

        # Läs tillbaka uppdaterad rad
        cur.execute(
            """
            SELECT
                CampaignID         AS campaign_id,
                CampaignName       AS name,
                CategoryID         AS category_id,
                DiscountPercentage AS discount_percentage,
                StartDate          AS start_date,
                EndDate            AS end_date
            FROM MarketingCampaigns
            WHERE CampaignID = ?
            """,
            (campaign_id,),
        )
        row = cur.fetchone()

    return dict(row)


