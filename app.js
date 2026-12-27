"use strict";

// The only place the API address is written. Local testing uses your own
// computer; anywhere else the live Render address is used.
const API_URL = ["localhost", "127.0.0.1"].includes(location.hostname)
  ? "http://127.0.0.1:5000"
  : 'https://expense-tracker-project-bepi.onrender.com/api/expenses';

const MAX_DESCRIPTION = 60;
const CATEGORY_COLORS = { Food: "#e07a1f", Transport: "#2a7de1", Bills: "#8a4fd0", Other: "#6b7280" };
const TOKEN_KEY = "expense-tracker-token";
const USER_KEY = "expense-tracker-user";

const $ = (selector) => document.querySelector(selector);
const loginView = $("#login-view");
const appView = $("#app-view");
const loginForm = $("#login-form");
const expenseForm = $("#expense-form");
const saveButton = $("#save-button");
const cancelButton = $("#cancel-edit");
const filterSelect = $("#filter");
const expenseList = $("#expense-list");
const listState = $("#list-state");
const dashboardState = $("#dashboard-state");
const dashboardBody = $("#dashboard-body");

const session = { token: null, username: null };
let editingId = null;
let listRequest = 0; // lets us ignore out-of-date list responses

// ---------- small helpers ----------
function remember(key, value) {
  try {
    if (value === null) sessionStorage.removeItem(key);
    else sessionStorage.setItem(key, value);
  } catch { /* storage can be blocked; the app still works until reload */ }
}

function recall(key) {
  try { return sessionStorage.getItem(key); } catch { return null; }
}

const money = (n) => "₦" + Number(n).toLocaleString("en-NG", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const compact = new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 });

function formatDate(iso) {
  return new Date(`${iso}T00:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

function todayISO() {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function setMessage(node, text, isError = false) {
  node.textContent = text;
  node.classList.toggle("is-error", isError && text !== "");
  node.classList.toggle("is-success", !isError && text !== "");
}

function setBusy(button, busy, label) {
  button.disabled = busy;
  button.textContent = label;
}

// One of: loading, error (with Try again), empty, success (hides the box).
function setState(box, kind, text = "", retry = null) {
  box.replaceChildren();
  box.dataset.kind = kind;
  box.hidden = kind === "success";
  if (kind === "success") return;
  box.append(element("p", "", text));
  if (retry) {
    const button = element("button", "secondary", "Try again");
    button.type = "button";
    button.addEventListener("click", retry);
    box.append(button);
  }
}

// ---------- talking to the API ----------
class ApiError extends Error {
  constructor(message, status, field) {
    super(message);
    this.status = status;
    this.field = field;
  }
}

async function api(path, { method = "GET", body, auth = true } = {}) {
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (auth && session.token) headers.Authorization = `Bearer ${session.token}`;

  let response;
  try {
    response = await fetch(API_URL + path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("Cannot reach the server. It may be waking up, so please try again in a moment.", 0);
  }

  const data = await response.json().catch(() => ({}));
  if (response.status === 401 && auth) endSession("Your session has ended. Please log in again.");
  if (!response.ok) throw new ApiError(data.error || "Something went wrong.", response.status, data.field);
  return data;
}

// ---------- field errors ----------
function clearFieldErrors(form) {
  form.querySelectorAll("[data-error]").forEach((node) => { node.textContent = ""; });
  form.querySelectorAll("[aria-invalid]").forEach((node) => node.removeAttribute("aria-invalid"));
}

function setFieldError(form, field, message) {
  const node = form.querySelector(`[data-error="${field}"]`);
  if (node) node.textContent = message;
  const input = form.elements[field];
  if (input) input.setAttribute("aria-invalid", "true");
}

function showFieldErrors(form, errors) {
  Object.entries(errors).forEach(([field, message]) => setFieldError(form, field, message));
  const first = Object.keys(errors).map((field) => form.elements[field]).find(Boolean);
  if (first) first.focus();
}

// ---------- login / logout ----------
function showLogin(notice = "") {
  appView.hidden = true;
  $("#session").hidden = true;
  loginView.hidden = false;
  setMessage($("#login-message"), notice, true);
}

function endSession(notice = "") {
  session.token = null;
  session.username = null;
  remember(TOKEN_KEY, null);
  remember(USER_KEY, null);
  showLogin(notice);
}

function showApp() {
  loginView.hidden = true;
  appView.hidden = false;
  $("#session").hidden = false;
  $("#whoami").textContent = session.username;
  filterSelect.value = "";
  setMessage($("#list-message"), "");
  resetForm();
  loadDashboard();
  loadExpenses();
}

function validateLogin(values) {
  const errors = {};
  if (!values.username) errors.username = "Username is required.";
  if (!values.password) errors.password = "Password is required.";
  return errors;
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearFieldErrors(loginForm);
  setMessage($("#login-message"), "");
  const values = {
    username: loginForm.elements.username.value.trim(),
    password: loginForm.elements.password.value,
  };
  const errors = validateLogin(values);
  if (Object.keys(errors).length) return showFieldErrors(loginForm, errors);

  const button = $("#login-button");
  setBusy(button, true, "Logging in...");
  try {
    const data = await api("/api/login", { method: "POST", body: values, auth: false });
    session.token = data.token;
    session.username = data.username;
    remember(TOKEN_KEY, data.token);
    remember(USER_KEY, data.username);
    loginForm.reset();
    showApp();
  } catch (err) {
    if (err.field) setFieldError(loginForm, err.field, err.message);
    else setMessage($("#login-message"), err.message, true);
  } finally {
    setBusy(button, false, "Log in");
  }
});

$("#logout").addEventListener("click", () => endSession());

// ---------- dashboard ----------
function statCard(label, value) {
  const card = element("div", "stat");
  card.append(element("span", "stat-label", label), element("strong", "stat-value", value));
  return card;
}

function renderSummary(summary) {
  const largest = summary.largest
    ? `${money(summary.largest.amount)} (${summary.largest.description})`
    : "None yet";
  $("#stats").replaceChildren(
    statCard("Total spent", money(summary.total)),
    statCard("Expenses", String(summary.count)),
    statCard("Average expense", money(summary.average)),
    statCard("Top category", summary.top_category || "None yet"),
    statCard("Largest expense", largest),
  );

  const categoryList = $("#category-bars");
  if (summary.count === 0) {
    categoryList.replaceChildren(element("li", "muted", "No expenses yet."));
  } else {
    categoryList.replaceChildren(...Object.entries(summary.per_category).map(([name, amount]) => {
      const share = summary.total > 0 ? (amount / summary.total) * 100 : 0;
      const row = element("li", "bar-row");
      const head = element("div", "bar-head");
      head.append(element("span", "", name), element("span", "", `${money(amount)} · ${Math.round(share)}%`));
      const track = element("div", "track");
      const fill = element("div", "fill");
      fill.style.width = `${share}%`;
      fill.style.background = CATEGORY_COLORS[name] || CATEGORY_COLORS.Other;
      track.append(fill);
      row.append(head, track);
      return row;
    }));
  }

  const monthBox = $("#month-bars");
  if (summary.by_month.length === 0) {
    monthBox.replaceChildren(element("p", "muted", "No expenses yet."));
  } else {
    const top = Math.max(...summary.by_month.map((m) => m.total));
    monthBox.replaceChildren(...summary.by_month.map(({ month, total }) => {
      const [year, number] = month.split("-").map(Number);
      const column = element("div", "month");
      const area = element("div", "month-area");
      const bar = element("div", "month-bar");
      bar.style.height = `${top > 0 ? Math.max((total / top) * 100, 2) : 2}%`;
      bar.title = money(total);
      area.append(bar);
      column.append(
        element("span", "month-value", compact.format(total)),
        area,
        element("span", "month-label", new Date(year, number - 1, 1).toLocaleDateString("en-GB", { month: "short", year: "2-digit" })),
      );
      return column;
    }));
  }
}

async function loadDashboard() {
  setState(dashboardState, "loading", "Loading...");
  dashboardBody.hidden = true;
  try {
    renderSummary(await api("/api/expenses/summary"));
    setState(dashboardState, "success");
    dashboardBody.hidden = false;
  } catch (err) {
    setState(dashboardState, "error", err.message, loadDashboard);
  }
}

// ---------- expense list ----------
function expenseRow(expense) {
  const item = element("li", "expense");

  const info = element("div", "expense-info");
  const meta = element("div", "expense-meta");
  const chip = element("span", "chip", expense.category);
  chip.style.setProperty("--chip", CATEGORY_COLORS[expense.category] || CATEGORY_COLORS.Other);
  meta.append(chip, element("span", "muted", formatDate(expense.date)));
  info.append(element("strong", "", expense.description), meta);

  const amount = element("span", "expense-amount", money(expense.amount));

  const edit = element("button", "secondary small", "Edit");
  edit.type = "button";
  edit.setAttribute("aria-label", `Edit ${expense.description}`);
  edit.addEventListener("click", () => startEdit(expense));

  const remove = element("button", "danger small", "Delete");
  remove.type = "button";
  remove.setAttribute("aria-label", `Delete ${expense.description}`);
  remove.addEventListener("click", () => deleteExpense(expense, remove));

  const actions = element("div", "row-actions");
  actions.append(edit, remove);
  item.append(info, amount, actions);
  return item;
}

async function loadExpenses() {
  const request = ++listRequest;
  const category = filterSelect.value;
  setState(listState, "loading", "Loading...");
  expenseList.replaceChildren();
  try {
    const query = category ? `?category=${encodeURIComponent(category)}` : "";
    const items = await api(`/api/expenses${query}`);
    if (request !== listRequest) return;
    if (items.length === 0) {
      setState(listState, "empty", category ? `No ${category} expenses yet.` : "No expenses yet.");
      return;
    }
    expenseList.replaceChildren(...items.map(expenseRow));
    setState(listState, "success");
  } catch (err) {
    if (request === listRequest) setState(listState, "error", err.message, loadExpenses);
  }
}

function refreshAll() {
  return Promise.all([loadDashboard(), loadExpenses()]);
}

async function deleteExpense(expense, button) {
  if (!confirm(`Delete "${expense.description}"?`)) return;
  const message = $("#list-message");
  setMessage(message, "");
  button.disabled = true;
  try {
    await api(`/api/expenses/${expense.id}`, { method: "DELETE" });
    if (editingId === expense.id) resetForm();
    setMessage(message, "Expense deleted.");
  } catch (err) {
    setMessage(message, err.message, true);
  }
  await refreshAll();
}

filterSelect.addEventListener("change", loadExpenses);

// ---------- add / edit form ----------
function saveLabel() {
  return editingId === null ? "Add expense" : "Save changes";
}

function resetForm() {
  editingId = null;
  expenseForm.reset();
  expenseForm.elements.date.value = todayISO();
  clearFieldErrors(expenseForm);
  $("#form-title").textContent = "Add an expense";
  saveButton.textContent = saveLabel();
  cancelButton.hidden = true;
}

function startEdit(expense) {
  clearFieldErrors(expenseForm);
  setMessage($("#form-message"), "");
  editingId = expense.id;
  expenseForm.elements.description.value = expense.description;
  expenseForm.elements.amount.value = expense.amount;
  expenseForm.elements.category.value = expense.category;
  expenseForm.elements.date.value = expense.date;
  $("#form-title").textContent = "Edit expense";
  saveButton.textContent = saveLabel();
  cancelButton.hidden = false;
  expenseForm.scrollIntoView({ behavior: "smooth", block: "center" });
  expenseForm.elements.description.focus();
}

cancelButton.addEventListener("click", () => {
  resetForm();
  setMessage($("#form-message"), "");
});

function readExpenseForm() {
  const { description, amount, category, date } = expenseForm.elements;
  return {
    description: description.value.trim(),
    amount: amount.value === "" ? NaN : Number(amount.value),
    category: category.value,
    date: date.value,
  };
}

function validateExpense(values) {
  const errors = {};
  if (!values.description) errors.description = "Description is required.";
  else if (values.description.length > MAX_DESCRIPTION) errors.description = `Use at most ${MAX_DESCRIPTION} characters.`;
  if (Number.isNaN(values.amount)) errors.amount = "Enter an amount.";
  else if (values.amount <= 0) errors.amount = "Amount must be greater than 0.";
  if (!values.category) errors.category = "Choose a category.";
  if (!values.date) errors.date = "Pick a date.";
  return errors;
}

expenseForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = $("#form-message");
  clearFieldErrors(expenseForm);
  setMessage(message, "");

  const values = readExpenseForm();
  const errors = validateExpense(values);
  if (Object.keys(errors).length) return showFieldErrors(expenseForm, errors);

  const editing = editingId !== null;
  setBusy(saveButton, true, "Saving...");
  try {
    await api(editing ? `/api/expenses/${editingId}` : "/api/expenses", {
      method: editing ? "PUT" : "POST",
      body: values,
    });
    resetForm();
    setMessage(message, editing ? "Expense updated." : "Expense added.");
    await refreshAll();
  } catch (err) {
    if (err.field) setFieldError(expenseForm, err.field, err.message);
    else setMessage(message, err.message, true);
  } finally {
    setBusy(saveButton, false, saveLabel());
  }
});

// ---------- start ----------
session.token = recall(TOKEN_KEY);
session.username = recall(USER_KEY);
if (session.token && session.username) showApp();
else showLogin();
