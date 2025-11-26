const API = "http://127.0.0.1:8000";
let token = localStorage.getItem("token") || null;
let currentUser = null;

const content = document.getElementById("content");
const btnLogin = document.getElementById("btn-login");
const btnLogout = document.getElementById("btn-logout");
const btnCart = document.getElementById("btn-cart");
const btnAdmin = document.getElementById("btn-admin");
const btnOrders = document.getElementById("btn-orders");
document.getElementById("btn-home").addEventListener("click", () => {
    showProducts();
});



// ---------------------- Helpers ----------------------

function setAuthUI() {
    const loggedIn = !!currentUser;

    if (loggedIn) {
        btnLogin.style.display = "none";
        btnLogout.style.display = "inline-block";
        btnCart.style.display = "inline-block";
        btnOrders.style.display = "inline-block";

        // Visa admin-knappen bara för admin
        if (currentUser.role === "admin") {
            btnAdmin.style.display = "inline-block";
        } else {
            btnAdmin.style.display = "none";
        }
    } else {
        btnLogin.style.display = "inline-block";
        btnLogout.style.display = "none";
        btnCart.style.display = "inline-block";
        btnOrders.style.display = "none";
        btnAdmin.style.display = "none";
    }
}


async function apiGet(url) {
    const res = await fetch(API + url, {
        headers: token ? { "Authorization": "Bearer " + token } : {}
    });
    if (!res.ok) {
        let msg = `Error ${res.status}`;
        try {
            const data = await res.json();
            if (data.detail) msg += `: ${JSON.stringify(data.detail)}`;
        } catch (_) {}
        throw new Error(msg);
    }
    return await res.json();
}

async function apiPost(url, body) {
    const res = await fetch(API + url, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            ...(token ? { "Authorization": "Bearer " + token } : {})
        },
        body: JSON.stringify(body)
    });
    if (!res.ok) {
        let msg = `Error ${res.status}`;
        try {
            const data = await res.json();
            if (data.detail) msg += `: ${JSON.stringify(data.detail)}`;
        } catch (_) {}
        throw new Error(msg);
    }
    return await res.json();
}

async function apiPatch(url, body) {
    const res = await fetch(API + url, {
        method: "PATCH",
        headers: {
            "Content-Type": "application/json",
            ...(token ? { "Authorization": "Bearer " + token } : {})
        },
        body: JSON.stringify(body)
    });
    if (!res.ok) {
        let msg = `Error ${res.status}`;
        try {
            const data = await res.json();
            if (data.detail) msg += `: ${JSON.stringify(data.detail)}`;
        } catch (_) {}
        throw new Error(msg);
    }
    return await res.json();
}

// ---------------------- Produkter ----------------------

async function showProducts() {
    const products = await apiGet("/products");

    content.innerHTML = "<h2>Produkter</h2>";

    products.forEach(p => {
        content.innerHTML += `
            <div class="product">
                <h3>${p.name}</h3>
                <p>Pris: ${p.price.toFixed(2)} kr</p>
                <p>Lager: ${p.stock_quantity ?? "?"}</p>
                <button onclick="addToCart(${p.product_id})">Lägg i varukorg</button>
            </div>
        `;
    });
}

async function addToCart(productId) {
    if (!token) {
        alert("Logga in först!");
        return;
    }

    try {
        const res = await apiPost("/cart/items", {
            product_id: productId,
            quantity: 1
        });

        if (res.detail) alert(res.detail);
        else alert("Tillagd i kundvagnen!");
    } catch (err) {
        alert(err.message);
    }
}

window.addToCart = addToCart;

// ---------------------- Login ----------------------

async function showLogin() {
    content.innerHTML = `
        <h2>Logga in</h2>
        <label>E-post:<br>
            <input id="email" placeholder="Email" type="email">
        </label>
        <br>
        <label>Lösenord:<br>
            <input id="pwd" placeholder="Lösenord" type="password">
        </label>
        <br><br>
        <button onclick="loginUser()">Logga in</button>
        <p>Registrering sker via /auth/register i Swagger eller direkt i databasen.</p>
    `;
}

async function loginUser() {
    const email = document.getElementById("email").value;
    const pwd = document.getElementById("pwd").value;

    const data = new URLSearchParams();
    data.append("username", email);
    data.append("password", pwd);

    const res = await fetch(API + "/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: data
    });

    const json = await res.json();

    if (res.ok && json.access_token) {
        // Spara token
        token = json.access_token;
        localStorage.setItem("token", token);

        // Hämta korrekt user-info från backend
        currentUser = await apiGet("/auth/me");

        // Uppdatera UI (nu vet vi om du är admin eller kund)
        setAuthUI();
        showProducts();
    } else {
        alert(json.detail || "Fel vid inloggning");
    }
}


window.loginUser = loginUser;

async function loadMe() {
    if (!token) {
        currentUser = null;
        setAuthUI();
        return;
    }
    try {
        currentUser = await apiGet("/auth/me");
    } catch (err) {
        console.warn("Kunde inte läsa /auth/me:", err.message);
        currentUser = null;
        token = null;
        localStorage.removeItem("token");
    }
    setAuthUI();
}

// ---------------------- Kundvagn ----------------------

async function showCart() {
    if (!token) {
        alert("Logga in först!");
        return;
    }

    try {
        const cart = await apiGet("/cart");

        // Backend returnerar en lista, men vi stödjer även ev. framtida { items: [...] }
        const items = cart.items ?? cart;

        content.innerHTML = `<h2>Kundvagn</h2>`;

        if (!items || !items.length) {
            content.innerHTML += `<p>Kundvagnen är tom.</p>`;
            return;
        }

        // Filtrera bort konstiga/trasiga rader
        const valid = items.filter(i => i && i.product_id);

        let total = 0;
        valid.forEach(i => {
            const price = Number(i.unit_price ?? i.price ?? 0);
            total += price * i.quantity;

            content.innerHTML += `
                <div class="cart-item">
                    <div>
                        <strong>${i.product_name}</strong><br>
                        Pris/st: ${price.toFixed(2)} kr<br>
                        Antal:
                        <button class="small" onclick="changeCartItemQuantity(${i.cart_item_id}, ${i.quantity - 1})">-</button>
                        <span style="display:inline-block; min-width:24px; text-align:center;">
                            ${i.quantity}
                        </span>
                        <button class="small" onclick="changeCartItemQuantity(${i.cart_item_id}, ${i.quantity + 1})">+</button>
                    </div>
                    <div>
                        Rad: ${(price * i.quantity).toFixed(2)} kr<br>
                        <button class="small" onclick="removeFromCart(${i.cart_item_id})">Ta bort</button>
                    </div>
                </div>
            `;
        });


        content.innerHTML += `
            <h3>Total: ${total.toFixed(2)} kr</h3>
            <button onclick="checkout()">Checkout</button>
        `;
    } catch (err) {
        content.innerHTML = `<p>Kunde inte ladda kundvagnen: ${err.message}</p>`;
    }
}

async function removeFromCart(cartItemId) {
    try {
        const res = await fetch(API + "/cart/items/" + cartItemId, {
            method: "DELETE",
            headers: token ? { "Authorization": "Bearer " + token } : {}
        });

        if (!res.ok) {
            alert("Kunde inte ta bort produkten");
            return;
        }

        showCart(); // ladda om kundvagnen
    } catch (err) {
        alert(err.message);
    }
}

window.removeFromCart = removeFromCart;

async function changeCartItemQuantity(cartItemId, newQuantity) {
    if (!token) {
        alert("Logga in först!");
        return;
    }

    // Om nya antalet är 0 eller mindre – ta bort raden helt
    if (newQuantity <= 0) {
        return removeFromCart(cartItemId);
    }

    try {
        const res = await fetch(API + "/cart/items/" + cartItemId, {
            method: "PATCH",
            headers: {
                "Content-Type": "application/json",
                ...(token ? { "Authorization": "Bearer " + token } : {})
            },
            body: JSON.stringify({ quantity: newQuantity })
        });

        if (!res.ok) {
            let msg = `Error ${res.status}`;
            try {
                const data = await res.json();
                if (data.detail) msg += `: ${JSON.stringify(data.detail)}`;
            } catch (_) {}
            alert(msg);
            return;
        }

        // Ladda om kundvagnen för att visa uppdaterat antal och total
        showCart();
    } catch (err) {
        alert(err.message);
    }
}

window.changeCartItemQuantity = changeCartItemQuantity;


async function checkout() {
    if (!token) {
        alert("Logga in först!");
        return;
    }

    try {
        const res = await fetch(API + "/cart/checkout", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                ...(token ? { "Authorization": "Bearer " + token } : {})
            },
            body: JSON.stringify("Credit Card")
        });

        const json = await res.json();

        if (!res.ok) {
            alert(json.detail || ("Fel: " + res.status));
            return;
        }

        alert("Order lagd! Order-ID: " + json.transaction_id);
        showProducts();
    } catch (err) {
        alert(err.message);
    }
}

window.checkout = checkout;

// ---------------------- Orderhistorik ----------------------

async function showOrders() {
    if (!token) {
        alert("Logga in först!");
        return;
    }

    try {
        const orders = await apiGet("/me/orders");

        content.innerHTML = `<h2>Mina ordrar</h2>`;

        if (!orders.length) {
            content.innerHTML += `<p>Du har inga ordrar än.</p>`;
            return;
        }

        orders.forEach(o => {
            content.innerHTML += `
                <div class="order-card" id="order-${o.transaction_id}">
                    <h3>Order #${o.transaction_id}</h3>
                    <p>Datum: ${o.order_date}</p>
                    <p>Totalt: ${o.total_amount.toFixed(2)} kr</p>
                    <p>Betalsätt: ${o.payment_method ?? "-"}</p>
                    <p>Status: ${o.order_status ?? "-"}</p>
                    <button class="small" onclick="showOrderDetails(${o.transaction_id})">Visa detaljer</button>
                    <div class="order-lines" id="order-lines-${o.transaction_id}"></div>
                </div>
            `;
        });
    } catch (err) {
        content.innerHTML = `<p>Kunde inte ladda orderhistorik: ${err.message}</p>`;
    }
}

async function showOrderDetails(transactionId) {
    if (!token) {
        alert("Logga in först!");
        return;
    }

    try {
        const order = await apiGet(`/me/orders/${transactionId}`);
        const container = document.getElementById(`order-lines-${transactionId}`);
        container.innerHTML = "";

        order.lines.forEach(line => {
            container.innerHTML += `
                <div class="order-line">
                    ${line.product_name} – ${line.quantity} st à ${line.price_at_purchase.toFixed(2)} kr
                    (rad: ${line.total_price.toFixed(2)} kr)
                </div>
            `;
        });
    } catch (err) {
        alert("Kunde inte hämta orderdetaljer: " + err.message);
    }
}

window.showOrderDetails = showOrderDetails;

// ---------------------- Adminpanel (produkter + kampanjer + users + customers) ----------------------

async function showAdmin() {
    if (!token) {
        alert("Logga in först!");
        return;
    }
    if (!currentUser || currentUser.role !== "admin") {
        alert("Endast admin har tillgång till denna vy.");
        return;
    }

    try {
        const [products, campaigns, users] = await Promise.all([
            apiGet("/admin/products"),
            apiGet("/admin/campaigns"),
            apiGet("/admin/users")
        ]);

        content.innerHTML = `<h2>Adminpanel</h2>`;

        // --- Produkter ---
        content.innerHTML += `<h3>Produkter</h3>`;
        products.forEach(p => {
        content.innerHTML += `
            <div class="admin-box">
                <h4>${p.name}</h4>
                <p>Produkt-ID: ${p.id}</p>
                <label>
                    Pris:
                    <input id="p${p.id}" value="${p.price}">
                </label>
                <label>
                    Lager:
                    <input id="s${p.id}" value="${p.stock_quantity ?? 0}">
                </label>
                <button class="small" onclick="updateProduct(${p.id})">Spara</button>
            </div>
        `;

        });

        // --- Kampanjer ---
        content.innerHTML += `<h3>Kampanjer</h3>`;
        campaigns.forEach(c => {
            content.innerHTML += `
                <div class="campaign-box">
                    <h4>Kampanj #${c.campaign_id}</h4>
                    <label>
                        Namn:
                        <input id="cname${c.campaign_id}" value="${c.name}">
                    </label>
                    <label>
                        Rabatt (%):
                        <input id="cdisc${c.campaign_id}" value="${c.discount_percentage}">
                    </label>
                    <button class="small" onclick="updateCampaign(${c.campaign_id})">Spara</button>
                </div>
            `;
        });

        // --- Users ---
        content.innerHTML += `<h3>Användare (Users)</h3>`;
        users.forEach(u => {
            content.innerHTML += `
                <div class="admin-box">
                    <h4>User #${u.user_id}</h4>
                    <p>Email: ${u.email}</p>
                    <p>Skapad: ${u.created_at}</p>
                    <label>
                        Roll:
                        <select id="urole${u.user_id}">
                            <option value="customer" ${u.role === "customer" ? "selected" : ""}>customer</option>
                            <option value="admin" ${u.role === "admin" ? "selected" : ""}>admin</option>
                            <option value="staff" ${u.role === "staff" ? "selected" : ""}>staff</option>
                        </select>
                    </label>
                    <label>
                        CustomerID:
                        <input id="ucust${u.user_id}" value="${u.customer_id ?? ""}" placeholder="kund-id (int)">
                    </label>
                    <div style="margin-top:6px;">
                        <button class="small" onclick="updateUserRole(${u.user_id})">Spara roll</button>
                    </div>
                </div>
            `;
        });

        // --- Skapa kund + user ---
        content.innerHTML += `
            <h3>Skapa ny kund + konto</h3>
            <div class="admin-box">
                <label>Förnamn:<br>
                    <input id="newcust-firstname" placeholder="Förnamn">
                </label>
                <label>Efternamn:<br>
                    <input id="newcust-lastname" placeholder="Efternamn">
                </label>
                <label>Email:<br>
                    <input id="newcust-email" placeholder="Email" type="email">
                </label>
                <label>Lösenord:<br>
                    <input id="newcust-password" placeholder="Lösenord" type="password">
                </label>
                <label>
                    Roll:
                    <select id="newcust-role">
                        <option value="customer">customer</option>
                        <option value="admin">admin</option>
                        <option value="staff">staff</option>
                    </select>
                </label>
                <br>
                <button class="small" onclick="createAdminCustomer()">Skapa kund</button>
            </div>
        `;

    } catch (err) {
        content.innerHTML = `<p>Kunde inte ladda admin-data: ${err.message}</p>`;
    }
}

async function updateProduct(id) {
    const newPrice = Number(document.getElementById("p" + id).value);
    const newStock = Number(document.getElementById("s" + id).value);

    try {
        const res = await apiPatch(`/admin/products/${id}`, {
            price: newPrice,
            stock_quantity: newStock
        });

        if (res.detail) alert(res.detail);
        else alert("Produkten uppdaterad!");
    } catch (err) {
        alert(err.message);
    }
}

async function updateCampaign(id) {
    const name = document.getElementById("cname" + id).value;
    const disc = Number(document.getElementById("cdisc" + id).value);

    try {
        const res = await apiPatch(`/admin/campaigns/${id}`, {
            name: name,
            discount_percentage: disc
        });

        if (res.detail) alert(res.detail);
        else alert("Kampanjen uppdaterad!");
    } catch (err) {
        alert(err.message);
    }
}

async function updateUserRole(userId) {
    const roleSel = document.getElementById("urole" + userId);
    const newRole = roleSel.value;

    try {
        const res = await apiPatch(`/admin/users/${userId}/role`, {
            role: newRole
        });

        if (res.detail) alert(res.detail);
        else alert("Roll uppdaterad!");
    } catch (err) {
        alert(err.message);
    }
}

async function linkUserCustomer(userId) {
    const custInput = document.getElementById("ucust" + userId);
    const custId = Number(custInput.value);

    if (!custId || isNaN(custId)) {
        alert("Ange ett giltigt CustomerID (heltal).");
        return;
    }

    try {
        const res = await apiPatch(`/admin/users/${userId}/link_customer`, {
            customer_id: custId
        });

        if (res.detail) alert(res.detail);
        else alert("User kopplad till kund!");
    } catch (err) {
        alert(err.message);
    }
}

async function createAdminCustomer() {
    const firstName = document.getElementById("newcust-firstname").value.trim();
    const lastName = document.getElementById("newcust-lastname").value.trim();
    const email = document.getElementById("newcust-email").value.trim();
    const password = document.getElementById("newcust-password").value;
    const role = document.getElementById("newcust-role").value;

    if (!firstName || !lastName || !email) {
        alert("Förnamn, efternamn och email måste fyllas i.");
        return;
    }

    if (!password) {
        alert("Ange lösenord");
        return;
    }

    try {
        const body = {
            first_name: firstName,
            last_name: lastName,
            email: email,
            password: password,
            create_user: true,   // skickas bara för att matcha modellen, backend bryr sig inte längre
            role: role
        };

        const res = await apiPost("/admin/customers", body);

        if (res.detail) {
            alert(res.detail);
        } else {
            alert("Kund + konto skapat!");
            // Ladda om admin-vyn så nya user/kund syns
            showAdmin();
        }
    } catch (err) {
        alert(err.message);
    }
}

window.updateProduct = updateProduct;
window.updateCampaign = updateCampaign;
window.updateUserRole = updateUserRole;
window.linkUserCustomer = linkUserCustomer;
window.createAdminCustomer = createAdminCustomer;

// ---------------------- Event Listeners ----------------------

btnLogin.onclick = showLogin;
btnCart.onclick = showCart;
btnOrders.onclick = showOrders;

btnLogout.onclick = () => {
    token = null;
    currentUser = null;
    localStorage.removeItem("token");
    setAuthUI();
    showProducts();
};

btnAdmin.onclick = showAdmin;

// ---------------------- Init ----------------------

(async () => {
    if (token) {
        await loadMe();
    } else {
        setAuthUI();
    }
    showProducts();
})();
