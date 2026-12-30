const API = "http://127.0.0.1:8000";
let products = [];
let activeCategory = "All";
let cart = JSON.parse(localStorage.getItem("novaCart") || "[]");

const grid = document.getElementById("product-grid");
const categoryList = document.getElementById("category-list");
const count = document.getElementById("result-count");
const formatPrice = value => "₹" + Number(value).toLocaleString("en-IN");

async function loadProducts() {
  try {
    const response = await fetch(`${API}/api/products`);
    if (!response.ok) throw new Error("Could not load products");
    products = await response.json();
    renderCategories();
    renderProducts(products);
  } catch (error) {
    grid.innerHTML = `<p class="chat-message error">${error.message}. Start FastAPI on port 8000.</p>`;
  }
}

function renderCategories() {
  const categories = ["All", ...new Set(products.map(p => p.category))];
  categoryList.innerHTML = categories.map(c => `<button class="category ${c === activeCategory ? "active" : ""}" data-category="${c}">${c}</button>`).join("");
  categoryList.querySelectorAll("button").forEach(button => button.addEventListener("click", () => {
    activeCategory = button.dataset.category;
    renderCategories();
    renderProducts(activeCategory === "All" ? products : products.filter(p => p.category === activeCategory));
  }));
}

function renderProducts(list) {
  count.textContent = `${list.length} product${list.length === 1 ? "" : "s"}`;
  grid.innerHTML = list.map(p => `
    <article class="product-card">
      <img src="${p.image_url}" alt="${p.name}" loading="lazy">
      <div class="product-info">
        <span class="product-category">${p.category}</span>
        <h3>${p.name}</h3>
        <p>${p.description}</p>
        <div class="product-bottom">
          <div><div class="price">${formatPrice(p.price)}</div><div class="availability">${p.availability ? "In stock" : "Out of stock"}</div></div>
          <button class="add-button" data-id="${p.id}" ${p.availability ? "" : "disabled"}>${p.availability ? "Add to Cart" : "Unavailable"}</button>
        </div>
      </div>
    </article>`).join("");
  grid.querySelectorAll(".add-button").forEach(button => button.addEventListener("click", () => addToCart(button.dataset.id)));
}

function addToCart(id) {
  const product = products.find(p => p.id === id);
  if (!product || !product.availability) return;
  const existing = cart.find(item => item.id === id);
  if (existing) existing.quantity += 1; else cart.push({id, quantity:1});
  saveCart();
}

function saveCart() {
  localStorage.setItem("novaCart", JSON.stringify(cart));
  renderCart();
}

function renderCart() {
  document.getElementById("cart-count").textContent = cart.reduce((sum,item) => sum + item.quantity,0);
  const items = cart.map(item => {
    const p = products.find(x => x.id === item.id);
    return p ? `<div class="cart-item"><img src="${p.image_url}" alt=""><div><strong>${p.name}</strong><br>${formatPrice(p.price)} × ${item.quantity}</div><button data-remove="${p.id}">×</button></div>` : "";
  }).join("");
  document.getElementById("cart-items").innerHTML = items || "<p>Your cart is empty.</p>";
  document.getElementById("cart-total").textContent = formatPrice(cart.reduce((sum,item) => {
    const p = products.find(x => x.id === item.id);
    return sum + (p ? p.price * item.quantity : 0);
  },0));
  document.querySelectorAll("[data-remove]").forEach(button => button.addEventListener("click", () => {
    cart = cart.filter(item => item.id !== button.dataset.remove);
    saveCart();
  }));
}

document.getElementById("search-button").addEventListener("click", () => {
  const term = document.getElementById("search-input").value.trim().toLowerCase();
  const filtered = products.filter(p => `${p.name} ${p.category} ${p.description} ${Object.values(p.specifications).join(" ")}`.toLowerCase().includes(term));
  activeCategory = "All"; renderCategories(); renderProducts(term ? filtered : products);
});
document.getElementById("search-input").addEventListener("keydown", e => { if(e.key==="Enter") document.getElementById("search-button").click(); });
document.getElementById("cart-button").addEventListener("click", () => {document.getElementById("cart-panel").classList.add("open");document.getElementById("cart-overlay").classList.add("open");});
document.getElementById("close-cart").addEventListener("click", closeCart);
document.getElementById("cart-overlay").addEventListener("click", closeCart);
function closeCart(){document.getElementById("cart-panel").classList.remove("open");document.getElementById("cart-overlay").classList.remove("open");}

loadProducts().then(renderCart);
