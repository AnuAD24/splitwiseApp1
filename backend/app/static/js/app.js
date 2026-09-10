(() => {
  const TOKEN_KEY = "fairshare_token";
  const app = document.getElementById("app");
  const state = { user: null, route: parseRoute() };

  function parseRoute() {
    const hash = location.hash.replace(/^#\/?/, "") || "";
    const parts = hash.split("/").filter(Boolean);
    if (!parts.length) return { name: "landing" };
    if (parts[0] === "login") return { name: "login" };
    if (parts[0] === "register") return { name: "register" };
    if (parts[0] === "app" && parts[1] === "share") return { name: "share" };
    if (parts[0] === "app" && parts[1] === "settle") return { name: "settle" };
    if (parts[0] === "app" && parts[1] === "friends" && parts[2]) {
      return { name: "friend", id: Number(parts[2]) };
    }
    if (parts[0] === "app") return { name: "dashboard" };
    return { name: "landing" };
  }

  function go(path) {
    location.hash = path.startsWith("/") ? path : `/${path}`;
  }

  function getToken() {
    return localStorage.getItem(TOKEN_KEY);
  }
  function setToken(token) {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  }

  async function api(path, options = {}) {
    const headers = { ...(options.headers || {}) };
    if (options.body && !headers["Content-Type"]) headers["Content-Type"] = "application/json";
    const token = getToken();
    if (token) headers.Authorization = `Bearer ${token}`;
    const res = await fetch(path, { ...options, headers });
    if (res.status === 204) return null;
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const detail =
        typeof data.detail === "string"
          ? data.detail
          : Array.isArray(data.detail)
            ? data.detail.map((d) => d.msg || JSON.stringify(d)).join(", ")
            : "Request failed";
      throw new Error(detail);
    }
    return data;
  }

  function money(v) {
    return new Intl.NumberFormat(undefined, { style: "currency", currency: "USD" }).format(Number(v));
  }
  function escapeHtml(str) {
    return String(str)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }
  function initials(name) {
    return name.split(/\s+/).slice(0, 2).map((p) => (p[0] || "").toUpperCase()).join("");
  }
  function avatar(name, color, size = 38) {
    return `<span class="avatar" style="background:${color};width:${size}px;height:${size}px;font-size:${size * 0.32}px">${initials(name)}</span>`;
  }
  function formatDate(iso) {
    return new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
  }
  function balanceClass(v) {
    const n = Number(v);
    if (Math.abs(n) < 0.005) return "balance-zero";
    return n > 0 ? "balance-pos" : "balance-neg";
  }

  function topbar() {
    const u = state.user;
    if (!u) {
      return `<header class="topbar">
        <a class="brand" href="#/"><span class="brand-mark">Fs</span> Fairshare</a>
        <div class="nav-actions">
          <a class="btn btn-ghost" href="#/login">Sign in</a>
          <a class="btn btn-primary" href="#/register">Get started</a>
        </div>
      </header>`;
    }
    return `<header class="topbar">
      <a class="brand" href="#/app"><span class="brand-mark">Fs</span> Fairshare</a>
      <nav class="nav-actions">
        <a class="btn btn-ghost" href="#/app">Dashboard</a>
        <a class="btn btn-accent" href="#/app/share">Share expense</a>
        <a class="btn btn-ghost" href="#/app/settle">Settle up</a>
        <div class="user-pill">${avatar(u.name, u.avatar_color, 28)}<span>${escapeHtml(u.name.split(" ")[0])}</span></div>
        <button class="btn btn-ghost" type="button" data-action="logout">Sign out</button>
      </nav>
    </header>`;
  }

  function landing() {
    return `<div class="shell">${topbar()}
      <section class="hero">
        <div>
          <p class="muted" style="letter-spacing:.12em;text-transform:uppercase;font-size:.78rem;font-weight:700">Itemized expense sharing</p>
          <h1>Fairshare</h1>
          <p class="lead">Split itemized bills with friends — assign juice to one person, share the main dish equally, and split tax across everyone.</p>
          <div class="hero-cta">
            <a class="btn btn-accent" href="#/register">Start splitting</a>
            <a class="btn btn-ghost" href="#/login">Sign in</a>
          </div>
        </div>
        <div class="hero-visual">
          <div class="balance-orb">
            <div class="label">Total balance</div>
            <div class="amount">+$42.10</div>
            <p class="hint">Due to you minus what you owe — positive means you're ahead.</p>
          </div>
          <div class="orb-chip">
            <div><div class="meta-title">Dinner at Cal Pep</div><div class="meta-sub">3 friends · tax split equally</div></div>
            <div class="balance-pos">itemized</div>
          </div>
        </div>
      </section>
    </div>`;
  }

  function auth(mode) {
    return `<div class="shell">${topbar()}
      <div class="auth-page"><div class="auth-card">
        <a class="brand" href="#/" style="margin-bottom:.5rem"><span class="brand-mark">Fs</span> Fairshare</a>
        <h1>${mode === "login" ? "Welcome back" : "Create account"}</h1>
        <p class="sub">${mode === "login" ? "Sign in to your dashboard." : "Demo: alex@fairshare.app / password123"}</p>
        <form class="form" data-form="${mode}">
          ${mode === "register" ? `<div class="field"><label>Name</label><input name="name" required /></div>` : ""}
          <div class="field"><label>Email</label><input name="email" type="email" required /></div>
          <div class="field"><label>Password</label><input name="password" type="password" minlength="6" required /></div>
          <p class="error" data-error hidden></p>
          <button class="btn btn-primary" type="submit">${mode === "login" ? "Sign in" : "Create account"}</button>
        </form>
        <p class="muted" style="margin-top:1rem;font-size:.92rem">
          ${mode === "login" ? `New? <a href="#/register">Register</a>` : `Have an account? <a href="#/login">Sign in</a>`}
        </p>
      </div></div>
    </div>`;
  }

  function expenseCard(e) {
    const items = e.items
      .map((it) => {
        const who =
          it.split === "person"
            ? `→ ${escapeHtml(it.assigned_user?.name || "someone")}`
            : "shared equally";
        return `<li><strong>${escapeHtml(it.name)}</strong> ${money(it.amount)} <span class="muted">(${who})</span></li>`;
      })
      .join("");
    return `<div class="row expense-card">
      ${avatar(e.payer.name, e.payer.avatar_color)}
      <div>
        <div class="meta-title">${escapeHtml(e.title)}</div>
        <div class="meta-sub">${escapeHtml(e.payer.name)} paid · ${formatDate(e.created_at)} · tax ${money(e.tax_amount)}</div>
        <ul class="item-list">${items}</ul>
      </div>
      <strong>${money(e.total_amount)}</strong>
    </div>`;
  }

  async function dashboard() {
    const d = await api("/api/dashboard");
    const oweRows =
      d.you_owe
        .map(
          (b) => `<div class="row clickable" data-nav="#/app/friends/${b.friend.id}">
            ${avatar(b.friend.name, b.friend.avatar_color)}
            <div><div class="meta-title">${escapeHtml(b.friend.name)}</div><div class="meta-sub">You owe</div></div>
            <span class="balance-neg">${money(b.amount)}</span>
          </div>`,
        )
        .join("") || `<div class="empty">You don't owe anyone.</div>`;

    const dueRows =
      d.owed_to_you
        .map(
          (b) => `<div class="row clickable" data-nav="#/app/friends/${b.friend.id}">
            ${avatar(b.friend.name, b.friend.avatar_color)}
            <div><div class="meta-title">${escapeHtml(b.friend.name)}</div><div class="meta-sub">Owes you</div></div>
            <span class="balance-pos">${money(b.amount)}</span>
          </div>`,
        )
        .join("") || `<div class="empty">Nobody owes you right now.</div>`;

    const friendLinks =
      d.friends
        .map(
          (f) => `<a class="chip" href="#/app/friends/${f.id}">${avatar(f.name, f.avatar_color, 22)} ${escapeHtml(f.name)}</a>`,
        )
        .join("") || `<span class="muted">Add friends by sharing an expense or email.</span>`;

    const myEx =
      d.my_expenses.map(expenseCard).join("") || `<div class="empty">No expenses yet. Share your first bill.</div>`;

    return `<div class="shell">${topbar()}
      <div class="section-head" style="margin-bottom:1.2rem">
        <div>
          <h1 style="font-size:clamp(2rem,4vw,2.6rem)">Dashboard</h1>
          <p class="muted">Your expenses, balances, and friends.</p>
        </div>
        <div class="hero-cta">
          <a class="btn btn-accent" href="#/app/share">Share expense</a>
          <a class="btn btn-primary" href="#/app/settle">Settle up</a>
        </div>
      </div>

      <div class="stats">
        <div class="stat">
          <div class="label">Total balance</div>
          <div class="value ${balanceClass(d.total_balance)}">${money(d.total_balance)}</div>
          <div class="muted" style="opacity:.75;margin-top:.4rem;font-size:.8rem;color:inherit">due to you − you owe</div>
        </div>
        <div class="stat">
          <div class="label">Total you owe</div>
          <div class="value">${money(d.total_you_owe)}</div>
        </div>
        <div class="stat">
          <div class="label">Total due to you</div>
          <div class="value">${money(d.total_due_to_you)}</div>
        </div>
      </div>

      <div class="grid-2">
        <section class="panel">
          <div class="section-head"><div><h2>Friends you owe</h2><p>Amounts you need to pay.</p></div></div>
          <div class="list">${oweRows}</div>
        </section>
        <section class="panel">
          <div class="section-head"><div><h2>Friends who owe you</h2><p>Amounts due to you.</p></div></div>
          <div class="list">${dueRows}</div>
        </section>
      </div>

      <section class="panel" style="margin-top:1rem">
        <div class="section-head">
          <div><h2>Friends</h2><p>Open a friend to see expenses they made.</p></div>
          <button class="btn btn-ghost" type="button" data-action="open-add-friend">Add friend</button>
        </div>
        <div class="chip-row">${friendLinks}</div>
      </section>

      <section class="panel" style="margin-top:1rem">
        <div class="section-head"><div><h2>My expenses</h2><p>Bills you were part of.</p></div></div>
        <div class="list">${myEx}</div>
      </section>
      <div id="modal-root"></div>
    </div>`;
  }

  async function friendPage(id) {
    const page = await api(`/api/friends/${id}`);
    const expenses =
      page.expenses.map(expenseCard).join("") ||
      `<div class="empty">${escapeHtml(page.friend.name)} hasn't paid for any shared bills yet.</div>`;
    const settlements =
      page.settlements
        .map(
          (s) => `<div class="row">
            ${avatar(s.from_user.name, s.from_user.avatar_color)}
            <div>
              <div class="meta-title">${escapeHtml(s.from_user.name)} paid ${escapeHtml(s.to_user.name)}</div>
              <div class="meta-sub">${formatDate(s.created_at)}${s.note ? ` · ${escapeHtml(s.note)}` : ""}</div>
            </div>
            <strong>${money(s.amount)}</strong>
          </div>`,
        )
        .join("") || `<div class="empty">No settlements yet.</div>`;

    return `<div class="shell">${topbar()}
      <p class="muted"><a href="#/app">← Dashboard</a></p>
      <div class="section-head" style="margin:1rem 0 1.25rem">
        <div style="display:flex;gap:1rem;align-items:center">
          ${avatar(page.friend.name, page.friend.avatar_color, 56)}
          <div>
            <h1 style="font-size:clamp(1.8rem,3vw,2.4rem)">${escapeHtml(page.friend.name)}</h1>
            <p class="muted">${escapeHtml(page.friend.email)}</p>
          </div>
        </div>
        <div style="text-align:right">
          <div class="muted" style="font-size:.8rem;text-transform:uppercase;letter-spacing:.1em">Balance with you</div>
          <div class="value ${balanceClass(page.balance)}" style="font-family:var(--font-display);font-size:1.6rem;font-weight:800">
            ${money(page.balance)}
          </div>
          <div class="meta-sub">you owe ${money(page.you_owe)} · they owe ${money(page.they_owe_you)}</div>
        </div>
      </div>

      <section class="panel">
        <div class="section-head"><div><h2>Expenses made by ${escapeHtml(page.friend.name.split(" ")[0])}</h2>
          <p>Bills this friend paid for.</p></div></div>
        <div class="list">${expenses}</div>
      </section>

      <section class="panel" style="margin-top:1rem">
        <div class="section-head"><div><h2>Settlements together</h2><p>Payments between you two.</p></div>
          <a class="btn btn-primary" href="#/app/settle">Settle up</a>
        </div>
        <div class="list">${settlements}</div>
      </section>
    </div>`;
  }

  async function sharePage() {
    const friends = await api("/api/friends");
    // Always include self
    const people = [state.user, ...friends.filter((f) => f.id !== state.user.id)];
    const peopleOptions = people
      .map((p) => `<option value="${p.id}">${escapeHtml(p.name)}</option>`)
      .join("");
    const peopleChips = people
      .map(
        (p) => `<label class="chip"><input type="checkbox" name="participant" value="${p.id}" ${
          p.id === state.user.id ? "checked" : ""
        } /> ${escapeHtml(p.name)}</label>`,
      )
      .join("");

    return `<div class="shell">${topbar()}
      <div class="section-head">
        <div>
          <h1 style="font-size:clamp(1.8rem,3vw,2.4rem)">Share expense</h1>
          <p class="muted">Itemized bill — assign items to a person or split equally, then add tax.</p>
        </div>
      </div>
      <section class="panel">
        <form class="form" data-form="share-expense" id="share-form">
          <div class="field"><label>Bill title</label><input name="title" placeholder="Dinner at Cal Pep" required /></div>
          <div class="field"><label>Who paid?</label>
            <select name="paid_by_id">${people.map((p) => `<option value="${p.id}" ${p.id === state.user.id ? "selected" : ""}>${escapeHtml(p.name)}</option>`).join("")}</select>
          </div>
          <div class="field"><label>Who was part of it?</label><div class="chip-row">${peopleChips}</div>
            <p class="muted" style="font-size:.85rem;margin-top:.35rem">Need someone new? Add them by email below first, or register another demo account.</p>
          </div>
          <div class="field"><label>Add friend by email</label>
            <div style="display:flex;gap:.5rem">
              <input id="quick-friend-email" type="email" placeholder="friend@email.com" style="flex:1" />
              <button class="btn btn-ghost" type="button" data-action="quick-add-friend">Add</button>
            </div>
          </div>

          <div class="section-head" style="margin-top:.5rem">
            <div><h2>Items</h2><p>Each line: person-assigned or shared equally.</p></div>
            <button class="btn btn-accent" type="button" data-action="add-item">Add item</button>
          </div>
          <div id="items-box" class="items-box"></div>

          <div class="field"><label>Tax (split equally among all participants)</label>
            <input name="tax_amount" type="number" min="0" step="0.01" value="0" /></div>
          <div class="field"><label>Notes (optional)</label><input name="notes" /></div>

          <div class="bill-preview panel" style="background:#fff">
            <div class="meta-title">Bill preview</div>
            <div id="bill-preview" class="muted" style="margin-top:.5rem">Add items to see totals.</div>
          </div>

          <p class="error" data-error hidden></p>
          <button class="btn btn-primary" type="submit">Create expense</button>
        </form>
      </section>
      <script type="application/json" id="people-json">${JSON.stringify(people).replace(/</g, "\\u003c")}</script>
    </div>`;
  }

  async function settlePage() {
    const d = await api("/api/dashboard");
    const options = d.you_owe
      .map((b) => `<option value="${b.friend.id}" data-amt="${b.amount}">${escapeHtml(b.friend.name)} (you owe ${money(b.amount)})</option>`)
      .join("");
    const allFriends = d.friends
      .map((f) => `<option value="${f.id}">${escapeHtml(f.name)}</option>`)
      .join("");

    return `<div class="shell">${topbar()}
      <div class="section-head">
        <div>
          <h1 style="font-size:clamp(1.8rem,3vw,2.4rem)">Settle up</h1>
          <p class="muted">Record a payment to a friend you owe. It updates both dashboards.</p>
        </div>
      </div>
      <section class="panel" style="max-width:520px">
        <form class="form" data-form="settle">
          <div class="field"><label>Pay to</label>
            <select name="to_user_id" required>
              <option value="">Select friend…</option>
              ${options || allFriends}
            </select>
          </div>
          <div class="field"><label>Amount paid</label>
            <input name="amount" type="number" min="0.01" step="0.01" required /></div>
          <div class="field"><label>Notes (optional)</label>
            <input name="note" placeholder="Venmo, cash, UPI…" /></div>
          <p class="error" data-error hidden></p>
          <button class="btn btn-primary" type="submit">Record payment</button>
        </form>
      </section>
      ${
        d.you_owe.length
          ? `<section class="panel" style="margin-top:1rem"><div class="section-head"><div><h2>You currently owe</h2></div></div>
              <div class="list">${d.you_owe
                .map(
                  (b) => `<div class="row">
                    ${avatar(b.friend.name, b.friend.avatar_color)}
                    <div class="meta-title">${escapeHtml(b.friend.name)}</div>
                    <span class="balance-neg">${money(b.amount)}</span>
                  </div>`,
                )
                .join("")}</div></section>`
          : `<p class="muted" style="margin-top:1rem">You're all settled — nice.</p>`
      }
    </div>`;
  }

  function peopleList() {
    const el = document.getElementById("people-json");
    return el ? JSON.parse(el.textContent) : [];
  }

  function selectedParticipants(form) {
    return [...form.querySelectorAll('input[name="participant"]:checked')].map((i) => Number(i.value));
  }

  function itemRowHtml(idx, people) {
    const opts = people.map((p) => `<option value="${p.id}">${escapeHtml(p.name)}</option>`).join("");
    return `<div class="item-row" data-item-idx="${idx}">
      <div class="field"><label>Item</label><input name="item_name_${idx}" placeholder="Juice / Main dish" required /></div>
      <div class="field"><label>Amount</label><input name="item_amount_${idx}" type="number" min="0.01" step="0.01" required data-preview /></div>
      <div class="field"><label>Split</label>
        <select name="item_split_${idx}" data-action="item-split-change">
          <option value="equal">Shared equally</option>
          <option value="person">Assigned to one person</option>
        </select>
      </div>
      <div class="field assign-field" hidden><label>Assigned to</label>
        <select name="item_user_${idx}">${opts}</select>
      </div>
      <button class="btn btn-danger" type="button" data-action="remove-item">Remove</button>
    </div>`;
  }

  function ensureItems() {
    const box = document.getElementById("items-box");
    if (!box || box.children.length) return;
    addItemRow();
  }

  function addItemRow() {
    const box = document.getElementById("items-box");
    if (!box) return;
    const idx = Date.now() + Math.floor(Math.random() * 1000);
    box.insertAdjacentHTML("beforeend", itemRowHtml(idx, peopleList()));
    updatePreview();
  }

  function updatePreview() {
    const form = document.getElementById("share-form");
    const preview = document.getElementById("bill-preview");
    if (!form || !preview) return;
    const rows = [...form.querySelectorAll(".item-row")];
    let itemsTotal = 0;
    const lines = rows.map((row) => {
      const name = row.querySelector('[name^="item_name_"]')?.value || "Item";
      const amount = Number(row.querySelector('[name^="item_amount_"]')?.value || 0);
      const split = row.querySelector('[name^="item_split_"]')?.value;
      itemsTotal += amount;
      return `${name}: ${money(amount)} (${split === "person" ? "assigned" : "equal"})`;
    });
    const tax = Number(form.tax_amount?.value || 0);
    const n = selectedParticipants(form).length || 1;
    preview.innerHTML = `
      <div>${lines.join("<br>") || "No items"}</div>
      <div style="margin-top:.5rem">Items: <strong>${money(itemsTotal)}</strong></div>
      <div>Tax (÷ ${n}): <strong>${money(tax)}</strong></div>
      <div>Total: <strong>${money(itemsTotal + tax)}</strong></div>`;
  }

  async function render() {
    state.route = parseRoute();
    const route = state.route;

    if (getToken() && !state.user) {
      try {
        state.user = await api("/api/auth/me");
      } catch {
        setToken(null);
        state.user = null;
      }
    }

    const needsAuth = ["dashboard", "share", "settle", "friend"].includes(route.name);
    if (needsAuth && !state.user) {
      go("/login");
      return;
    }
    if (["landing", "login", "register"].includes(route.name) && state.user) {
      go("/app");
      return;
    }

    try {
      if (route.name === "landing") app.innerHTML = landing();
      else if (route.name === "login") app.innerHTML = auth("login");
      else if (route.name === "register") app.innerHTML = auth("register");
      else if (route.name === "dashboard") app.innerHTML = await dashboard();
      else if (route.name === "friend") app.innerHTML = await friendPage(route.id);
      else if (route.name === "share") {
        app.innerHTML = await sharePage();
        ensureItems();
      } else if (route.name === "settle") app.innerHTML = await settlePage();
      else app.innerHTML = landing();
    } catch (err) {
      app.innerHTML = `<div class="shell">${topbar()}<p class="error">${escapeHtml(err.message)}</p></div>`;
    }
  }

  document.addEventListener("click", async (e) => {
    const nav = e.target.closest("[data-nav]");
    if (nav) {
      go(nav.getAttribute("data-nav").replace(/^#/, ""));
      return;
    }
    const el = e.target.closest("[data-action]");
    if (!el) return;
    const action = el.getAttribute("data-action");

    if (action === "logout") {
      setToken(null);
      state.user = null;
      go("/");
      return;
    }
    if (action === "add-item") {
      addItemRow();
      return;
    }
    if (action === "remove-item") {
      el.closest(".item-row")?.remove();
      updatePreview();
      return;
    }
    if (action === "item-split-change") {
      const row = el.closest(".item-row");
      const assign = row?.querySelector(".assign-field");
      if (assign) assign.hidden = el.value !== "person";
      updatePreview();
      return;
    }
    if (action === "quick-add-friend") {
      const email = document.getElementById("quick-friend-email")?.value?.trim();
      if (!email) return;
      try {
        await api("/api/friends", { method: "POST", body: JSON.stringify({ email }) });
        await render();
      } catch (err) {
        alert(err.message);
      }
      return;
    }
    if (action === "open-add-friend") {
      const email = prompt("Friend's registered email:");
      if (!email) return;
      try {
        await api("/api/friends", { method: "POST", body: JSON.stringify({ email }) });
        await render();
      } catch (err) {
        alert(err.message);
      }
    }
  });

  document.addEventListener("input", (e) => {
    if (e.target.closest("#share-form")) updatePreview();
  });
  document.addEventListener("change", (e) => {
    if (e.target.closest("#share-form")) updatePreview();
  });

  document.addEventListener("submit", async (e) => {
    const form = e.target.closest("form[data-form]");
    if (!form) return;
    e.preventDefault();
    const type = form.dataset.form;
    const errEl = form.querySelector("[data-error]");
    if (errEl) {
      errEl.hidden = true;
      errEl.textContent = "";
    }
    const fd = new FormData(form);

    try {
      if (type === "login" || type === "register") {
        const body =
          type === "login"
            ? { email: fd.get("email"), password: fd.get("password") }
            : { name: fd.get("name"), email: fd.get("email"), password: fd.get("password") };
        const res = await api(`/api/auth/${type}`, { method: "POST", body: JSON.stringify(body) });
        setToken(res.access_token);
        state.user = res.user;
        go("/app");
        return;
      }

      if (type === "share-expense") {
        const participant_ids = selectedParticipants(form);
        if (!participant_ids.length) throw new Error("Select at least one participant");
        const items = [...form.querySelectorAll(".item-row")].map((row) => {
          const idx = row.getAttribute("data-item-idx");
          const split = fd.get(`item_split_${idx}`);
          const item = {
            name: fd.get(`item_name_${idx}`),
            amount: Number(fd.get(`item_amount_${idx}`)),
            split,
          };
          if (split === "person") item.assigned_user_id = Number(fd.get(`item_user_${idx}`));
          return item;
        });
        if (!items.length) throw new Error("Add at least one item");

        await api("/api/expenses", {
          method: "POST",
          body: JSON.stringify({
            title: fd.get("title"),
            paid_by_id: Number(fd.get("paid_by_id")),
            participant_ids,
            items,
            tax_amount: Number(fd.get("tax_amount") || 0),
            notes: fd.get("notes") || null,
          }),
        });
        go("/app");
        return;
      }

      if (type === "settle") {
        await api("/api/settlements", {
          method: "POST",
          body: JSON.stringify({
            to_user_id: Number(fd.get("to_user_id")),
            amount: Number(fd.get("amount")),
            note: fd.get("note") || null,
          }),
        });
        go("/app");
      }
    } catch (err) {
      if (errEl) {
        errEl.hidden = false;
        errEl.textContent = err.message;
      } else alert(err.message);
    }
  });

  window.addEventListener("hashchange", () => render());
  render();
})();
