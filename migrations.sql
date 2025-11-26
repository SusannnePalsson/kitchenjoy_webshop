-- Users-tabell (login/roller)
CREATE TABLE IF NOT EXISTS Users (
    UserID        INTEGER PRIMARY KEY AUTOINCREMENT,
    CustomerID    INTEGER,
    Email         TEXT NOT NULL UNIQUE,
    PasswordHash  TEXT NOT NULL,
    Role          TEXT NOT NULL,
    CreatedAt     TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (CustomerID) REFERENCES Customers(CustomerID)
);

-- Lägg till lagersaldo på Products (kommentera bort om kolumnen redan finns)
--ALTER TABLE Products ADD COLUMN StockQuantity INTEGER DEFAULT 0;

-- Carts & CartItems
CREATE TABLE IF NOT EXISTS Carts (
    CartID     INTEGER PRIMARY KEY AUTOINCREMENT,
    UserID     INTEGER NOT NULL,
    Status     TEXT NOT NULL,
    CreatedAt  TEXT NOT NULL DEFAULT (datetime('now')),
    UpdatedAt  TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (UserID) REFERENCES Users(UserID)
);

CREATE TABLE IF NOT EXISTS CartItems (
    CartItemID INTEGER PRIMARY KEY AUTOINCREMENT,
    CartID     INTEGER NOT NULL,
    ProductID  INTEGER NOT NULL,
    Quantity   INTEGER NOT NULL,
    UnitPrice  REAL NOT NULL,
    CreatedAt  TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (CartID)    REFERENCES Carts(CartID),
    FOREIGN KEY (ProductID) REFERENCES Products(ProductID)
);

-- Kampanjer (MarketingCampaigns)
CREATE TABLE IF NOT EXISTS MarketingCampaigns (
    CampaignID         INTEGER PRIMARY KEY,
    CampaignName       TEXT NOT NULL,
    CategoryID         INTEGER,
    DiscountPercentage INTEGER NOT NULL,
    StartDate          TEXT NOT NULL,
    EndDate            TEXT NOT NULL,
    FOREIGN KEY (CategoryID) REFERENCES ProductCategories(CategoryID)
);
