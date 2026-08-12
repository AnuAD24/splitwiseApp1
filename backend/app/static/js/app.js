(() => {
  const TOKEN_KEY = "fairshare_token";
  const app = document.getElementById("app");

  const state = {
    user: null,
    route: parseRoute(),
  };

  function parseRoute() {
    const hash = location.hash.replace(/^#\/?/, "") || "";
    const parts = hash.split("/").filter(Boolean);
    if (!parts.length) return { name: "landing" };
    if (parts[0] === "login") return { name: "login" };
    if (parts[0] === "register") return { name: "register" };
    if (parts[0] === "app" && parts[1] === "groups" && parts[2]) {
      return { name: "group", id: Number(parts[2]) };
    }
    if (parts[0] === "app") return { name: "dashboard" };
    return { name: "landing" };
  }

  function go(path) {
    location.hash = path;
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
            ? data.detail.map((d) => d.msg || d).join(", ")
            : "Request failed";
      throw new Error(detail);
    }
    return data;
  }

  function money(value, currency = "USD") {
    return new Intl.NumberFormat(undefined, {
      style: "currency",
      currency,
      minimumFractionDigits: 2,
    }).format(Number(value));
  }

  function balanceText(value, currency = "USD") {
    const n = Number(value);
    const abs = money(Math.abs(n), currency);
    if (Math.abs(n) < 0.005) return `<span class="balance-zero">settled up</span>`;
    if (n > 0) return `<span class="balance-pos">owed ${abs}</span>`;
    return `<span class="balance-neg">owe ${abs}</span>`;
  }

  function initials(name) {
    return name
      .split(/\s+/)
      .slice(0, 2)
      .map((p) => (p[0] || "").toUpperCase())
      .join("");
  }

  function avatar(name, color, size = 38) {
    return `<span class="avatar" style="background:${color};width:${size}px;height:${size}px;font-size:${size * 0.32}px" title="${escapeHtml(name)}">${initials(name)}</span>`;
  }

  function formatDate(iso) {
    return new Date(iso).toLocaleDateString(undefined, {
      month: "short",
      day: "numeric",
      year: "numeric",
    });
  }

  function escapeHtml(str) {
    return String(str)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  function topbar({ showUser = true } = {}) {
    const user = state.user;
    let actions = "";
    if (user && showUser) {
      actions = `
        <div class="user-pill">
          ${avatar(user.name, user.avatar_color, 28)}
          <span>${escapeHtml(user.name.split(" ")[0])}</span>
        </div>
        <button class="btn btn-ghost" type="button" data-action="logout">Sign out</button>`;
    } else if (!user) {
      actions = `
        <a class="btn btn-ghost" href="#/login">Sign in</a>
        <a class="btn btn-primary" href="#/register">Get started</a>`;
    } else {
      actions = `<button class="btn btn-ghost" type="button" data-action="logout">Sign out</button>`;
    }
    return `
      <header class="topbar">
        <a class="brand" href="${user ? "#/app" : "#/"}"><span class="brand-mark">Fs</span> Fairshare</a>
        <div class="nav-actions">${actions}</div>
      </header>`;
  }

  function landingView() {
    return `
      <div class="shell">
        ${topbar()}
        <section class="hero">
          <div>
            <p class="muted" style="letter-spacing:0.12em;text-transform:uppercase;font-size:0.78rem;font-weight:700">Expense splitting, clarified</p>
            <h1>Fairshare</h1>
            <p class="lead">Track shared costs, settle balances without the spreadsheet guilt, and keep trips and roommates honest.</p>
            <div class="hero-cta">
              <a class="btn btn-accent" href="#/register">Start splitting</a>
              <a class="btn btn-ghost" href="#/login">I already have an account</a>
            </div>
          </div>
          <div class="hero-visual" aria-hidden="true">
            <div class="balance-orb">
              <div class="label">Your net across groups</div>
              <div class="amount">+$84.20</div>
              <p class="hint">Three friends settled dinner. One roommate still owes utilities.</p>
            </div>
            <div class="orb-chip">
              <div>
                <div class="meta-title">Barcelona Trip</div>
                <div class="meta-sub">4 people · EUR</div>
              </div>
              <div class="balance-pos">owed €42.10</div>
            </div>
          </div>
        </section>
      </div>`;
  }

  function authView(mode) {
    const title = mode === "login" ? "Welcome back" : "Create your ledger";
    const sub =
      mode === "login"
        ? "Sign in to see balances across your groups."
        : "Join in under a minute. Demo accounts use password123.";
    return `
      <div class="shell">
        ${topbar({ showUser: false })}
        <div class="auth-page">
          <div class="auth-card">
            <a class="brand" href="#/" style="margin-bottom:0.5rem"><span class="brand-mark">Fs</span> Fairshare</a>
            <h1>${title}</h1>
            <p class="sub">${sub}</p>
            <form class="form" data-form="${mode}">
              ${
                mode === "register"
                  ? `<div class="field"><label for="name">Name</label><input id="name" name="name" required /></div>`
                  : ""
              }
              <div class="field"><label for="email">Email</label><input id="email" name="email" type="email" required autocomplete="email" /></div>
              <div class="field"><label for="password">Password</label><input id="password" name="password" type="password" required minlength="6" /></div>
              <p class="error" data-error hidden></p>
              <button class="btn btn-primary" type="submit">${mode === "login" ? "Sign in" : "Create account"}</button>
            </form>
            <p class="muted" style="margin-top:1rem;font-size:0.92rem">
              ${
                mode === "login"
                  ? `New here? <a href="#/register">Create an account</a>`
                  : `Already splitting? <a href="#/login">Sign in</a>`
              }
            </p>
          </div>
        </div>
      </div>`;
  }

  async function dashboardView() {
    const data = await api("/api/dashboard");
    const groups = data.groups
      .map(
        (g) => `
        <div class="row clickable" data-nav="#/app/groups/${g.id}">
          ${avatar(g.name, "#1a332b")}
          <div>
            <div class="meta-title">${escapeHtml(g.name)}</div>
            <div class="meta-sub">${g.member_count} members · ${escapeHtml(g.currency)}</div>
          </div>
          ${balanceText(g.your_balance, g.currency)}
        </div>`,
      )
      .join("") || `<div class="empty">No groups yet. Create one to start splitting.</div>`;

    const recent =
      data.recent_expenses
        .map(
          (e) => `
        <div class="row">
          ${avatar(e.payer.name, e.payer.avatar_color)}
          <div>
            <div class="meta-title">${escapeHtml(e.description)}</div>
            <div class="meta-sub">${escapeHtml(e.payer.name)} · ${formatDate(e.expense_date)}</div>
          </div>
          <strong>${money(e.amount)}</strong>
        </div>`,
        )
        .join("") || `<div class="empty">Expenses will show up here.</div>`;

    return `
      <div class="shell">
        ${topbar()}
        <div class="stats">
          <div class="stat"><div class="label">You owe</div><div class="value">${money(data.you_owe)}</div></div>
          <div class="stat"><div class="label">You are owed</div><div class="value">${money(data.you_are_owed)}</div></div>
          <div class="stat"><div class="label">Net balance</div><div class="value">${money(data.net_balance)}</div></div>
        </div>
        <div class="grid-2">
          <section class="panel">
            <div class="section-head">
              <div><h2>Groups</h2><p>Trips, apartments, and shared tabs.</p></div>
              <button class="btn btn-accent" type="button" data-action="open-create-group">New group</button>
            </div>
            <div class="list">${groups}</div>
          </section>
          <section class="panel">
            <div class="section-head"><div><h2>Recent</h2><p>Latest expenses across your groups.</p></div></div>
            <div class="list">${recent}</div>
          </section>
        </div>
      </div>
      <div id="modal-root"></div>`;
  }

  async function groupView(id) {
    const [group, expenses, balances, settlements] = await Promise.all([
      api(`/api/groups/${id}`),
      api(`/api/groups/${id}/expenses`),
      api(`/api/groups/${id}/balances`),
      api(`/api/groups/${id}/settlements`),
    ]);
    const yourNet = balances.nets.find((n) => n.user.id === state.user.id)?.net || "0";
    const tab = sessionStorage.getItem(`group-tab-${id}`) || "expenses";

    const members = group.members
      .map(
        (m) => `
        <span class="chip">
          ${avatar(m.user.name, m.user.avatar_color, 22)}
          ${escapeHtml(m.user.name)}${m.is_admin ? " · admin" : ""}
        </span>`,
      )
      .join("");

    let body = "";
    if (tab === "expenses") {
      body = `
        <section class="panel"><div class="list">
          ${
            expenses
              .map(
                (e) => `
              <div class="row">
                ${avatar(e.payer.name, e.payer.avatar_color)}
                <div>
                  <div class="meta-title">${escapeHtml(e.description)}</div>
                  <div class="meta-sub">${escapeHtml(e.payer.name)} paid · ${escapeHtml(e.category)} · ${formatDate(e.expense_date)} · ${escapeHtml(e.split_type)}</div>
                </div>
                <div style="text-align:right">
                  <strong>${money(e.amount, group.currency)}</strong>
                  <div><button class="btn btn-danger" type="button" data-action="delete-expense" data-id="${e.id}">Delete</button></div>
                </div>
              </div>`,
              )
              .join("") || `<div class="empty">No expenses yet.</div>`
          }
        </div></section>`;
    } else if (tab === "balances") {
      body = `
        <div class="grid-2">
          <section class="panel">
            <div class="section-head"><div><h2>Net per person</h2><p>Positive means the group owes them.</p></div></div>
            <div class="list">
              ${balances.nets
                .map(
                  (n) => `
                <div class="row">
                  ${avatar(n.user.name, n.user.avatar_color)}
                  <div class="meta-title">${escapeHtml(n.user.name)}</div>
                  ${balanceText(n.net, group.currency)}
                </div>`,
                )
                .join("")}
            </div>
          </section>
          <section class="panel">
            <div class="section-head"><div><h2>Simplified</h2><p>Fewest payments to settle everyone.</p></div></div>
            <div class="list">
              ${
                balances.simplified
                  .map(
                    (edge) => `
                  <div class="row">
                    ${avatar(edge.from_user.name, edge.from_user.avatar_color)}
                    <div>
                      <div class="meta-title">${escapeHtml(edge.from_user.name)} → ${escapeHtml(edge.to_user.name)}</div>
                      <div class="meta-sub">Suggested repayment</div>
                    </div>
                    <strong>${money(edge.amount, group.currency)}</strong>
                  </div>`,
                  )
                  .join("") || `<div class="empty">Everyone is settled up.</div>`
              }
            </div>
          </section>
        </div>`;
    } else {
      body = `
        <section class="panel">
          <div class="section-head">
            <div><h2>Settlements</h2><p>Record cash, Venmo, or bank transfers.</p></div>
            <button class="btn btn-primary" type="button" data-action="open-settle">Record payment</button>
          </div>
          <div class="list">
            ${
              settlements
                .map(
                  (s) => `
                <div class="row">
                  ${avatar(s.from_user.name, s.from_user.avatar_color)}
                  <div>
                    <div class="meta-title">${escapeHtml(s.from_user.name)} paid ${escapeHtml(s.to_user.name)}</div>
                    <div class="meta-sub">${formatDate(s.created_at)}${s.note ? ` · ${escapeHtml(s.note)}` : ""}</div>
                  </div>
                  <strong>${money(s.amount, group.currency)}</strong>
                </div>`,
                )
                .join("") || `<div class="empty">No settlements recorded.</div>`
            }
          </div>
        </section>`;
    }

    return `
      <div class="shell" data-group-id="${group.id}" data-currency="${escapeHtml(group.currency)}">
        ${topbar()}
        <div class="section-head" style="margin-bottom:1.25rem">
          <div>
            <p class="muted" style="margin-bottom:0.35rem"><a href="#/app">← All groups</a></p>
            <h1 style="font-size:clamp(2rem,4vw,2.8rem)">${escapeHtml(group.name)}</h1>
            <p class="muted" style="margin-top:0.4rem;max-width:48ch">${escapeHtml(group.description || "Shared expenses for this group.")}</p>
          </div>
          <div style="text-align:right">
            <div class="muted" style="font-size:0.8rem;text-transform:uppercase;letter-spacing:0.1em">Your balance</div>
            <div style="font-family:var(--font-display);font-size:1.6rem;font-weight:800">${balanceText(yourNet, group.currency)}</div>
          </div>
        </div>
        <div class="chip-row">
          ${members}
          <button class="btn btn-ghost" type="button" data-action="open-member">Add member</button>
        </div>
        <div class="tabs">
          <button type="button" class="tab ${tab === "expenses" ? "active" : ""}" data-action="set-tab" data-tab="expenses">Expenses</button>
          <button type="button" class="tab ${tab === "balances" ? "active" : ""}" data-action="set-tab" data-tab="balances">Balances</button>
          <button type="button" class="tab ${tab === "settle" ? "active" : ""}" data-action="set-tab" data-tab="settle">Settle up</button>
          <div class="spacer"></div>
          <button class="btn btn-accent" type="button" data-action="open-expense">Add expense</button>
        </div>
        ${body}
      </div>
      <script type="application/json" id="group-json">${JSON.stringify(group).replace(/</g, "\\u003c")}</script>
      <div id="modal-root"></div>`;
  }

  function createGroupModalHtml() {
    return `
      <div class="modal-backdrop" data-action="close-modal">
        <div class="modal" onclick="event.stopPropagation()">
          <h2>New group</h2>
          <p class="muted" style="margin-bottom:1rem">Invite people by the email they registered with.</p>
          <form class="form" data-form="create-group">
            <div class="field"><label>Name</label><input name="name" required /></div>
            <div class="field"><label>Description</label><textarea name="description" rows="2"></textarea></div>
            <div class="field"><label>Currency</label>
              <select name="currency">
                <option>USD</option><option>EUR</option><option>GBP</option><option>INR</option>
              </select>
            </div>
            <div class="field"><label>Member emails (optional)</label>
              <input name="emails" placeholder="friend@email.com, roommate@email.com" />
            </div>
            <p class="error" data-error hidden></p>
            <div class="modal-actions">
              <button class="btn btn-ghost" type="button" data-action="close-modal">Cancel</button>
              <button class="btn btn-primary" type="submit">Create group</button>
            </div>
          </form>
        </div>
      </div>`;
  }

  function expenseModalHtml(group) {
    const members = group.members.map((m) => m.user);
    const options = members
      .map((m) => `<option value="${m.id}" ${m.id === state.user.id ? "selected" : ""}>${escapeHtml(m.name)}</option>`)
      .join("");
    const chips = members
      .map(
        (m) => `
        <label class="chip">
          <input type="checkbox" name="participant" value="${m.id}" checked />
          ${escapeHtml(m.name)}
        </label>`,
      )
      .join("");
    return `
      <div class="modal-backdrop" data-action="close-modal">
        <div class="modal" onclick="event.stopPropagation()">
          <h2>Add expense</h2>
          <p class="muted" style="margin-bottom:1rem">Split equally, by exact amounts, or by shares.</p>
          <form class="form" data-form="create-expense" data-group-id="${group.id}">
            <div class="field"><label>Description</label><input name="description" required /></div>
            <div class="field"><label>Amount (${escapeHtml(group.currency)})</label>
              <input name="amount" type="number" min="0.01" step="0.01" required /></div>
            <div class="field"><label>Paid by</label><select name="paid_by_id">${options}</select></div>
            <div class="field"><label>Category</label>
              <select name="category">
                <option>general</option><option>food</option><option>travel</option>
                <option>stay</option><option>utilities</option><option>home</option><option>fun</option>
              </select>
            </div>
            <div class="field"><label>Split type</label>
              <select name="split_type" data-action="split-change">
                <option value="equal">Equal</option>
                <option value="exact">Exact amounts</option>
                <option value="shares">Shares / weights</option>
              </select>
            </div>
            <div class="field"><label>Participants</label><div class="chip-row">${chips}</div></div>
            <div data-split-extra></div>
            <p class="error" data-error hidden></p>
            <div class="modal-actions">
              <button class="btn btn-ghost" type="button" data-action="close-modal">Cancel</button>
              <button class="btn btn-primary" type="submit">Save expense</button>
            </div>
          </form>
        </div>
      </div>`;
  }

  function settleModalHtml(group) {
    const members = group.members.map((m) => m.user);
    const options = members.map((m) => `<option value="${m.id}">${escapeHtml(m.name)}</option>`).join("");
    const other = members.find((m) => m.id !== state.user.id)?.id || members[0].id;
    return `
      <div class="modal-backdrop" data-action="close-modal">
        <div class="modal" onclick="event.stopPropagation()">
          <h2>Record payment</h2>
          <form class="form" data-form="create-settle" data-group-id="${group.id}" style="margin-top:1rem">
            <div class="field"><label>From</label><select name="from_user_id">${members.map((m) => `<option value="${m.id}" ${m.id === state.user.id ? "selected" : ""}>${escapeHtml(m.name)}</option>`).join("")}</select></div>
            <div class="field"><label>To</label><select name="to_user_id">${members.map((m) => `<option value="${m.id}" ${m.id === other ? "selected" : ""}>${escapeHtml(m.name)}</option>`).join("")}</select></div>
            <div class="field"><label>Amount (${escapeHtml(group.currency)})</label>
              <input name="amount" type="number" min="0.01" step="0.01" required /></div>
            <div class="field"><label>Note</label><input name="note" placeholder="Venmo, cash…" /></div>
            <p class="error" data-error hidden></p>
            <div class="modal-actions">
              <button class="btn btn-ghost" type="button" data-action="close-modal">Cancel</button>
              <button class="btn btn-primary" type="submit">Save</button>
            </div>
          </form>
        </div>
      </div>`;
  }

  function memberModalHtml(groupId) {
    return `
      <div class="modal-backdrop" data-action="close-modal">
        <div class="modal" onclick="event.stopPropagation()">
          <h2>Add member</h2>
          <p class="muted" style="margin-bottom:1rem">They must already have a Fairshare account.</p>
          <form class="form" data-form="add-member" data-group-id="${groupId}">
            <div class="field"><label>Email</label><input name="email" type="email" required /></div>
            <p class="error" data-error hidden></p>
            <div class="modal-actions">
              <button class="btn btn-ghost" type="button" data-action="close-modal">Cancel</button>
              <button class="btn btn-primary" type="submit">Add</button>
            </div>
          </form>
        </div>
      </div>`;
  }

  function currentGroup() {
    const el = document.getElementById("group-json");
    return el ? JSON.parse(el.textContent) : null;
  }

  function openModal(html) {
    const root = document.getElementById("modal-root");
    if (root) root.innerHTML = html;
  }

  function closeModal() {
    const root = document.getElementById("modal-root");
    if (root) root.innerHTML = "";
  }

  function renderSplitExtra(form) {
    const type = form.split_type.value;
    const box = form.querySelector("[data-split-extra]");
    const selected = [...form.querySelectorAll('input[name="participant"]:checked')].map((i) => i.value);
    const group = currentGroup();
    if (!group || !box) return;
    const members = group.members.map((m) => m.user).filter((m) => selected.includes(String(m.id)));
    if (type === "exact") {
      box.innerHTML = members
        .map(
          (m) => `
          <div class="field"><label>${escapeHtml(m.name)} owes</label>
            <input type="number" min="0" step="0.01" name="exact_${m.id}" required /></div>`,
        )
        .join("");
    } else if (type === "shares") {
      box.innerHTML = members
        .map(
          (m) => `
          <div class="field"><label>${escapeHtml(m.name)} shares</label>
            <input type="number" min="0.01" step="0.01" name="share_${m.id}" value="1" required /></div>`,
        )
        .join("");
    } else {
      box.innerHTML = "";
    }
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

    if ((route.name === "dashboard" || route.name === "group") && !state.user) {
      go("/login");
      return;
    }
    if ((route.name === "landing" || route.name === "login" || route.name === "register") && state.user) {
      go("/app");
      return;
    }

    try {
      if (route.name === "landing") app.innerHTML = landingView();
      else if (route.name === "login") app.innerHTML = authView("login");
      else if (route.name === "register") app.innerHTML = authView("register");
      else if (route.name === "dashboard") app.innerHTML = await dashboardView();
      else if (route.name === "group") app.innerHTML = await groupView(route.id);
      else app.innerHTML = landingView();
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
    if (action === "close-modal") {
      closeModal();
      return;
    }
    if (action === "open-create-group") {
      openModal(createGroupModalHtml());
      return;
    }
    if (action === "open-expense") {
      openModal(expenseModalHtml(currentGroup()));
      return;
    }
    if (action === "open-settle") {
      openModal(settleModalHtml(currentGroup()));
      return;
    }
    if (action === "open-member") {
      openModal(memberModalHtml(state.route.id));
      return;
    }
    if (action === "set-tab") {
      sessionStorage.setItem(`group-tab-${state.route.id}`, el.getAttribute("data-tab"));
      await render();
      return;
    }
    if (action === "delete-expense") {
      if (!confirm("Delete this expense?")) return;
      await api(`/api/expenses/${el.getAttribute("data-id")}`, { method: "DELETE" });
      await render();
      return;
    }
    if (action === "split-change") {
      renderSplitExtra(el.form);
    }
  });

  document.addEventListener("change", (e) => {
    if (e.target.matches('input[name="participant"]') || e.target.matches('[data-action="split-change"]')) {
      const form = e.target.form;
      if (form && form.dataset.form === "create-expense") renderSplitExtra(form);
    }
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

      if (type === "create-group") {
        const emails = String(fd.get("emails") || "")
          .split(/[,\s]+/)
          .map((s) => s.trim())
          .filter(Boolean);
        await api("/api/groups", {
          method: "POST",
          body: JSON.stringify({
            name: fd.get("name"),
            description: fd.get("description") || null,
            currency: fd.get("currency"),
            member_emails: emails,
          }),
        });
        closeModal();
        await render();
        return;
      }

      if (type === "create-expense") {
        const participants = [...form.querySelectorAll('input[name="participant"]:checked')].map((i) =>
          Number(i.value),
        );
        const split = fd.get("split_type");
        const body = {
          description: fd.get("description"),
          amount: Number(fd.get("amount")),
          paid_by_id: Number(fd.get("paid_by_id")),
          split_type: split,
          category: fd.get("category"),
          participant_ids: participants,
        };
        if (split === "exact") {
          body.shares = participants.map((uid) => ({
            user_id: uid,
            amount: Number(fd.get(`exact_${uid}`)),
          }));
        }
        if (split === "shares") {
          body.shares = participants.map((uid) => ({
            user_id: uid,
            shares: Number(fd.get(`share_${uid}`)),
          }));
        }
        await api(`/api/groups/${form.dataset.groupId}/expenses`, {
          method: "POST",
          body: JSON.stringify(body),
        });
        closeModal();
        await render();
        return;
      }

      if (type === "create-settle") {
        await api(`/api/groups/${form.dataset.groupId}/settlements`, {
          method: "POST",
          body: JSON.stringify({
            from_user_id: Number(fd.get("from_user_id")),
            to_user_id: Number(fd.get("to_user_id")),
            amount: Number(fd.get("amount")),
            note: fd.get("note") || undefined,
          }),
        });
        sessionStorage.setItem(`group-tab-${form.dataset.groupId}`, "settle");
        closeModal();
        await render();
        return;
      }

      if (type === "add-member") {
        await api(`/api/groups/${form.dataset.groupId}/members`, {
          method: "POST",
          body: JSON.stringify({ email: fd.get("email") }),
        });
        closeModal();
        await render();
      }
    } catch (err) {
      if (errEl) {
        errEl.hidden = false;
        errEl.textContent = err.message;
      } else {
        alert(err.message);
      }
    }
  });

  window.addEventListener("hashchange", () => {
    render();
  });

  render();
})();
