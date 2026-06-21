from flask import Flask, render_template_string, request, jsonify
import sqlite3
import os
from datetime import datetime, timedelta, date
from data import init_db, seed_data, DB_PATH, get_db

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__,
            template_folder=os.path.join(BASE_DIR, 'templates'),
            static_folder=os.path.join(BASE_DIR, 'static'))

# ---------- Bonsai ASCII renderer ----------
def render_bonsai(categories):
    """Render an ASCII bonsai tree where branches/leaves reflect category health."""
    if not categories:
        return "       (no tree yet — add a category)\n"

    blossoms = sum(1 for c in categories if c['pct_used'] < 70)
    fallen = sum(1 for c in categories if c['pct_used'] > 100)
    healthy = sum(1 for c in categories if 70 <= c['pct_used'] <= 100)

    # Use symbols based on health
    def leaf(i):
        if i < blossoms: return '✿'
        if i < blossoms + healthy: return '❀'
        return '·'

    # Build a stylized canopy
    leaves = [leaf(i) for i in range(max(15, len(categories)*2))]
    L = leaves

    tree = []
    tree.append(f"             {L[0]} {L[1]} {L[2]} {L[3]} {L[4]}")
    tree.append(f"          {L[5]} ❀ ✿ ❀ ✿ ❀ {L[6]}")
    tree.append(f"         {L[7]} ✿ ❀ ✿ ❀ ✿ ❀ {L[8]}")
    tree.append(f"          {L[9]} ❀ ✿ ❀ ✿ {L[10]}")
    tree.append(f"            \\  |  /  /")
    tree.append(f"             \\ | / /")
    tree.append(f"              \\|//")
    tree.append(f"               ||")
    tree.append(f"              /||\\")
    tree.append(f"             / || \\")
    tree.append(f"        ____/__||__\\____")
    tree.append(f"       |~~~~~~~~~~~~~~~~|")
    tree.append(f"        \\______________/")

    # Sprinkle fallen leaves at the bottom
    if fallen > 0:
        tree.append("   " + "  ".join(["🍂"] * min(fallen, 5)))
    return "\n".join(tree)


def compute_bonsai():
    conn = get_db()
    cats = conn.execute("SELECT * FROM categories").fetchall()
    result_cats = []
    total_budget = 0
    total_spent = 0
    for c in cats:
        spent_row = conn.execute(
            "SELECT COALESCE(SUM(amount),0) AS s FROM transactions WHERE category_id=?",
            (c['id'],)
        ).fetchone()
        spent = spent_row['s']
        pct = (spent / c['budget'] * 100) if c['budget'] > 0 else 0
        if pct < 70:
            status = 'healthy'
        elif pct <= 100:
            status = 'near'
        else:
            status = 'over'
        health = max(0.0, min(1.0, 1.0 - (pct/100.0)*0.7))
        result_cats.append({
            'id': c['id'], 'name': c['name'], 'pct_used': round(pct,1),
            'status': status, 'health': round(health,2)
        })
        total_budget += c['budget']
        total_spent += spent
    conn.close()
    overall = max(0.0, min(1.0, 1.0 - (total_spent/total_budget*0.8) if total_budget>0 else 1.0))
    blossoms = sum(1 for c in result_cats if c['pct_used'] < 70)
    fallen = sum(1 for c in result_cats if c['pct_used'] > 100)
    return {
        'overall_health': round(overall,2),
        'categories': result_cats,
        'blossoms': blossoms,
        'fallen_leaves': fallen,
        'tree_ascii': render_bonsai(result_cats)
    }

# ---------- API ----------
@app.route('/api/categories', methods=['GET'])
def list_categories():
    conn = get_db()
    rows = conn.execute("SELECT * FROM categories ORDER BY id").fetchall()
    out = []
    for r in rows:
        s = conn.execute("SELECT COALESCE(SUM(amount),0) AS s FROM transactions WHERE category_id=?", (r['id'],)).fetchone()['s']
        out.append({
            'id': r['id'], 'name': r['name'], 'budget': r['budget'],
            'spent': round(s,2), 'color': r['color'], 'icon': r['icon']
        })
    conn.close()
    return jsonify({'categories': out})

@app.route('/api/categories', methods=['POST'])
def add_category():
    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    budget = float(data.get('budget') or 0)
    icon = data.get('icon') or '🌿'
    if not name or budget <= 0:
        return jsonify({'error': 'invalid'}), 400
    palette = ['#4a7c59','#6b9b7b','#8fbc8f','#a8d5ba','#5f8a6c','#3e6b48','#7aa37e']
    conn = get_db()
    color = palette[conn.execute("SELECT COUNT(*) c FROM categories").fetchone()['c'] % len(palette)]
    cur = conn.execute("INSERT INTO categories(name,budget,icon,color,created_at) VALUES(?,?,?,?,?)",
                       (name, budget, icon, color, date.today().isoformat()))
    conn.commit()
    cid = cur.lastrowid
    conn.close()
    return jsonify({'id': cid, 'name': name, 'budget': budget, 'spent': 0.0,
                    'color': color, 'icon': icon, 'created_at': date.today().isoformat()})

@app.route('/api/categories/<int:cid>', methods=['PUT'])
def update_category(cid):
    data = request.get_json() or {}
    conn = get_db()
    row = conn.execute("SELECT * FROM categories WHERE id=?", (cid,)).fetchone()
    if not row:
        conn.close(); return jsonify({'error':'not found'}), 404
    name = data.get('name', row['name'])
    budget = float(data.get('budget', row['budget']))
    icon = data.get('icon', row['icon'])
    conn.execute("UPDATE categories SET name=?, budget=?, icon=? WHERE id=?", (name,budget,icon,cid))
    conn.commit()
    conn.close()
    return jsonify({'id':cid,'name':name,'budget':budget,'icon':icon})

@app.route('/api/categories/<int:cid>', methods=['DELETE'])
def delete_category(cid):
    conn = get_db()
    conn.execute("DELETE FROM transactions WHERE category_id=?", (cid,))
    conn.execute("DELETE FROM categories WHERE id=?", (cid,))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'deleted_id': cid})

@app.route('/api/transactions', methods=['GET'])
def list_transactions():
    cid = request.args.get('category_id')
    start = request.args.get('start')
    end = request.args.get('end')
    q = "SELECT * FROM transactions WHERE 1=1"
    params = []
    if cid: q += " AND category_id=?"; params.append(cid)
    if start: q += " AND date>=?"; params.append(start)
    if end: q += " AND date<=?"; params.append(end)
    q += " ORDER BY date DESC, id DESC"
    conn = get_db()
    rows = conn.execute(q, params).fetchall()
    out = [{'id':r['id'],'category_id':r['category_id'],'amount':r['amount'],
            'description':r['description'],'date':r['date']} for r in rows]
    conn.close()
    return jsonify({'transactions': out})

@app.route('/api/transactions', methods=['POST'])
def add_transaction():
    data = request.get_json() or {}
    cid = int(data.get('category_id'))
    amount = float(data.get('amount') or 0)
    desc = data.get('description','')
    d = data.get('date') or date.today().isoformat()
    if amount <= 0:
        return jsonify({'error':'invalid amount'}), 400
    conn = get_db()
    cur = conn.execute("INSERT INTO transactions(category_id,amount,description,date) VALUES(?,?,?,?)",
                       (cid, amount, desc, d))
    conn.commit()
    tid = cur.lastrowid
    s = conn.execute("SELECT COALESCE(SUM(amount),0) AS s FROM transactions WHERE category_id=?", (cid,)).fetchone()['s']
    conn.close()
    return jsonify({'id':tid,'category_id':cid,'amount':amount,'description':desc,'date':d,
                    'new_category_spent': round(s,2)})

@app.route('/api/transactions/<int:tid>', methods=['DELETE'])
def delete_transaction(tid):
    conn = get_db()
    conn.execute("DELETE FROM transactions WHERE id=?", (tid,))
    conn.commit()
    conn.close()
    return jsonify({'success':True, 'deleted_id':tid})

@app.route('/api/summary/weekly')
def weekly_summary():
    offset = int(request.args.get('offset', 0))
    today = date.today() - timedelta(days=offset*7)
    days = []
    conn = get_db()
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        ds = d.isoformat()
        row = conn.execute("SELECT COALESCE(SUM(amount),0) AS s, COUNT(*) AS c FROM transactions WHERE date=?", (ds,)).fetchone()
        days.append({
            'date': ds,
            'day': d.strftime('%a'),
            'total_spent': round(row['s'],2),
            'transactions': row['c']
        })
    conn.close()
    return jsonify({'week': days})

@app.route('/api/bonsai')
def bonsai():
    return jsonify(compute_bonsai())

@app.route('/api/prune', methods=['POST'])
def prune():
    conn = get_db()
    count = conn.execute("SELECT COUNT(*) c FROM transactions").fetchone()['c']
    total = conn.execute("SELECT COALESCE(SUM(amount),0) s FROM transactions").fetchone()['s']
    label = datetime.now().strftime('%B %Y')
    conn.execute("INSERT INTO archived_months(month_label,archived_at,transaction_count,total_spent) VALUES(?,?,?,?)",
                 (label, datetime.now().isoformat(), count, total))
    conn.execute("DELETE FROM transactions")
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'archived_count': count, 'month': label})


INDEX_HTML = r"""
<!doctype html>
<html lang="en" data-bs-theme="dark">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>🌳 BudgetBonsai — Tend Your Finances</title>
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.0/font/bootstrap-icons.css">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500&display=swap" rel="stylesheet">
<style>
:root{
  --bg:#0d1612; --surface:#142420; --surface-2:#1b3029;
  --accent:#6b9b7b; --accent-strong:#8fbc8f;
  --text:#e8e0c9; --muted:#9aa89a;
  --brown:#3e2c1f; --gold:#d4af37;
  --danger:#c45a4e; --warn:#d8a657;
}
*{box-sizing:border-box}
body{
  font-family:'Inter',sans-serif;
  background: radial-gradient(ellipse at top, #1a2e26 0%, var(--bg) 60%);
  color:var(--text); min-height:100vh; margin:0;
}
.navbar-brand{font-weight:700; font-size:1.3rem; color:var(--accent-strong)!important;cursor:pointer}
.navbar{background:rgba(13,22,18,0.85)!important; backdrop-filter:blur(10px); border-bottom:1px solid #243831;}
.progress-thin{height:6px; background:#243831; border-radius:4px; overflow:hidden}
.progress-thin .bar{height:100%; transition:width 0.6s ease; background:linear-gradient(90deg,var(--accent),var(--accent-strong))}
.hero{
  background: linear-gradient(135deg, #142420 0%, #1b3029 100%);
  border:1px solid #2a4239; border-radius:16px; padding:32px;
  box-shadow:0 10px 40px rgba(0,0,0,0.4);
}
#bonsai-tree{
  font-family:'JetBrains Mono', monospace;
  font-size:1.05rem; line-height:1.25;
  color:var(--accent-strong); white-space:pre; text-align:center;
  transition:all 1.2s ease;
  text-shadow:0 0 12px rgba(143,188,143,0.3);
}
.stat-badge{
  display:inline-flex; align-items:center; gap:8px;
  padding:10px 18px; border-radius:999px;
  background:rgba(107,155,123,0.12); border:1px solid #2a4239;
  font-weight:600;
}
.card-zen{
  background:var(--surface); border:1px solid #2a4239; border-radius:12px;
  transition:all 0.2s ease;
}
.card-zen:hover{transform:translateY(-2px); box-shadow:0 8px 24px rgba(0,0,0,0.4); border-color:var(--accent);}
.btn-zen{
  background:linear-gradient(135deg,var(--accent),var(--accent-strong));
  color:#0d1612; border:none; font-weight:600;
  transition:all 0.2s ease;
}
.btn-zen:hover{transform:translateY(-1px); box-shadow:0 4px 12px rgba(143,188,143,0.4); color:#0d1612;}
.bar-green{background:linear-gradient(90deg,#4a7c59,#8fbc8f)}
.bar-yellow{background:linear-gradient(90deg,#d8a657,#e6c179)}
.bar-red{background:linear-gradient(90deg,#c45a4e,#e07a6e)}
.status-pill{font-size:0.8rem; padding:3px 10px; border-radius:999px; font-weight:600}
.status-healthy{background:rgba(143,188,143,0.2); color:var(--accent-strong)}
.status-near{background:rgba(216,166,87,0.2); color:#e6c179}
.status-over{background:rgba(196,90,78,0.2); color:#e07a6e}
#weekly-chart{
  font-family:'JetBrains Mono', monospace;
  font-size:1.4rem; color:var(--accent-strong);
  white-space:pre; text-align:center;
  background:var(--surface); padding:18px; border-radius:10px; border:1px solid #2a4239;
}
.day-col{cursor:pointer; transition:all 0.2s ease}
.day-col:hover{color:var(--gold)}
.day-today{border:2px solid var(--gold)!important;}
.txn-row{display:flex; justify-content:space-between; align-items:center; padding:8px 10px; border-bottom:1px solid #243831;}
.txn-row:last-child{border-bottom:none}
.section-title{
  font-weight:700; font-size:1.4rem; margin-bottom:1rem;
  color:var(--accent-strong);
  border-left:4px solid var(--accent); padding-left:12px;
}
.modal-content{background:var(--surface); border:1px solid var(--accent); color:var(--text);}
@keyframes leafFall {
  from{transform:translateY(-20px);opacity:0}
  to{transform:translateY(0);opacity:1}
}
@keyframes blossomPulse {
  0%,100%{text-shadow:0 0 12px rgba(143,188,143,0.3)}
  50%{text-shadow:0 0 20px rgba(212,175,55,0.6)}
}
#bonsai-tree.pulse{animation:blossomPulse 3s ease-in-out infinite}
.icon-pick{font-size:1.4rem; padding:6px 10px; cursor:pointer; border-radius:8px; background:#1b3029; border:1px solid #2a4239}
.icon-pick.sel{border-color:var(--accent-strong); background:#2a4239}
footer{color:var(--muted); padding:30px 0; text-align:center; font-size:0.9rem; border-top:1px solid #243831; margin-top:60px;}
.form-control,.form-select{background:#0d1612; border-color:#2a4239; color:var(--text)}
.form-control:focus,.form-select:focus{background:#0d1612;color:var(--text);border-color:var(--accent);box-shadow:0 0 0 0.2rem rgba(107,155,123,0.25)}
</style>
</head>
<body>

<nav class="navbar sticky-top">
  <div class="container-fluid px-4">
    <span class="navbar-brand" onclick="document.getElementById('bonsai-section').scrollIntoView({behavior:'smooth'})">
      🌳 BudgetBonsai
    </span>
    <div class="d-flex align-items-center gap-3 flex-grow-1 justify-content-end" style="max-width:400px">
      <small id="month-label" class="text-muted"></small>
      <div class="flex-grow-1">
        <small id="budget-total" class="d-block text-end" style="color:var(--muted)">$0 / $0</small>
        <div class="progress-thin mt-1" title="" id="header-bar-wrap">
          <div class="bar" id="header-bar" style="width:0%"></div>
        </div>
      </div>
    </div>
  </div>
</nav>

<div class="container my-4">

  <!-- Section 1: Bonsai -->
  <section id="bonsai-section" class="hero mb-5">
    <div class="d-flex justify-content-between align-items-start flex-wrap mb-3">
      <h2 class="section-title m-0">Your Bonsai</h2>
      <button class="btn btn-outline-warning btn-sm" onclick="openPrune()">
        <i class="bi bi-scissors"></i> Prune Tree
      </button>
    </div>
    <pre id="bonsai-tree" class="pulse">loading...</pre>
    <div class="text-center mt-4 d-flex flex-wrap gap-3 justify-content-center">
      <span class="stat-badge">🌸 Blossoms: <span id="b-blossoms">0</span></span>
      <span class="stat-badge">🍂 Fallen Leaves: <span id="b-fallen">0</span></span>
      <span class="stat-badge">💚 Tree Health: <span id="b-health">0</span>%</span>
    </div>
  </section>

  <!-- Section 2: Weekly summary -->
  <section class="mb-5">
    <div class="d-flex justify-content-between align-items-center mb-3 flex-wrap">
      <h2 class="section-title m-0">Weekly Summary</h2>
      <div class="btn-group btn-group-sm" role="group">
        <button class="btn btn-outline-light active" id="btn-thisweek" onclick="loadWeek(0)">This Week</button>
        <button class="btn btn-outline-light" id="btn-lastweek" onclick="loadWeek(1)">Last Week</button>
      </div>
    </div>
    <pre id="weekly-chart">loading...</pre>
    <div class="table-responsive mt-3">
      <table class="table table-dark table-hover align-middle" style="background:var(--surface)">
        <thead><tr><th>Day</th><th>Date</th><th>Total Spent</th><th># Transactions</th></tr></thead>
        <tbody id="weekly-table"></tbody>
      </table>
    </div>
  </section>

  <!-- Section 3: Category breakdown -->
  <section class="mb-5">
    <h2 class="section-title">Category Breakdown</h2>
    <div id="cat-grid" class="row g-3"></div>

    <!-- Section 4: Add Category -->
    <div class="card-zen p-4 mt-4">
      <h5 class="mb-3" style="color:var(--accent-strong)"><i class="bi bi-plus-circle"></i> Add New Category</h5>
      <div class="row g-2 align-items-end">
        <div class="col-md-4"><label class="form-label small">Name</label>
          <input type="text" class="form-control" id="newcat-name" placeholder="e.g. Gym"></div>
        <div class="col-md-3"><label class="form-label small">Monthly Budget</label>
          <input type="number" class="form-control" id="newcat-budget" placeholder="0.00" step="0.01"></div>
        <div class="col-md-3"><label class="form-label small">Icon</label>
          <div id="icon-picker" class="d-flex gap-1 flex-wrap">
            <span class="icon-pick sel" data-icon="🌿">🌿</span>
            <span class="icon-pick" data-icon="🍃">🍃</span>
            <span class="icon-pick" data-icon="🌱">🌱</span>
            <span class="icon-pick" data-icon="🌲">🌲</span>
            <span class="icon-pick" data-icon="🌸">🌸</span>
            <span class="icon-pick" data-icon="🍂">🍂</span>
          </div>
        </div>
        <div class="col-md-2"><button class="btn btn-zen w-100" onclick="addCategory()">Add</button></div>
      </div>
    </div>
  </section>
</div>

<!-- Prune Modal -->
<div class="modal fade" id="pruneModal" tabindex="-1">
  <div class="modal-dialog modal-dialog-centered">
    <div class="modal-content">
      <div class="modal-header"><h5 class="modal-title">🌿 Prune Your Bonsai</h5>
        <button class="btn-close btn-close-white" data-bs-dismiss="modal"></button></div>
      <div class="modal-body">
        <pre style="font-family:'JetBrains Mono';color:var(--accent-strong);text-align:center;font-size:0.9rem">
       ✿ ❀ ✿
        \|/
         |
        /|\
       _|_|_
        </pre>
        <p id="prune-msg" class="mt-3">Loading…</p>
        <small class="text-muted">Your budget limits will be preserved. This cannot be undone.</small>
      </div>
      <div class="modal-footer">
        <button class="btn btn-secondary" data-bs-dismiss="modal">Cancel</button>
        <button class="btn btn-warning" onclick="confirmPrune()"><i class="bi bi-scissors"></i> Confirm Prune</button>
      </div>
    </div>
  </div>
</div>

<footer>
  🌱 BudgetBonsai — Tend your finances · DB: <code id="db-path"></code> · Data resets monthly with Prune · v1.0.0
</footer>

<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"></script>
<script>
const STATE = { categories: [], transactions: [], week: [], filterDate:null, weekOffset:0, selectedIcon:'🌿' };
const $ = s => document.querySelector(s);

async function api(url, opts={}){
  const r = await fetch(url, {headers:{'Content-Type':'application/json'}, ...opts});
  return r.json();
}

function fmt(n){ return '$' + Number(n).toFixed(2); }

async function refreshAll(){
  const [cats, txs, bon] = await Promise.all([
    api('/api/categories'), api('/api/transactions'), api('/api/bonsai')
  ]);
  STATE.categories = cats.categories;
  STATE.transactions = txs.transactions;
  renderHeader();
  renderBonsai(bon);
  renderCategories();
  await loadWeek(STATE.weekOffset);
}

function renderHeader(){
  const totalB = STATE.categories.reduce((a,c)=>a+c.budget,0);
  const totalS = STATE.categories.reduce((a,c)=>a+c.spent,0);
  const pct = totalB>0 ? Math.min(100, totalS/totalB*100) : 0;
  $('#budget-total').textContent = fmt(totalS) + ' / ' + fmt(totalB);
  const bar = $('#header-bar');
  bar.style.width = pct + '%';
  bar.className = 'bar ' + (pct<70?'bar-green':pct<90?'bar-yellow':'bar-red');
  $('#header-bar-wrap').title = pct.toFixed(1)+'% used';
  $('#month-label').textContent = new Date().toLocaleString('default',{month:'long', year:'numeric'});
}

function renderBonsai(b){
  $('#bonsai-tree').textContent = b.tree_ascii;
  $('#b-blossoms').textContent = b.blossoms;
  $('#b-fallen').textContent = b.fallen_leaves;
  $('#b-health').textContent = Math.round(b.overall_health*100);
}

function renderCategories(){
  const grid = $('#cat-grid');
  grid.innerHTML = '';
  STATE.categories.forEach(c => {
    const pct = c.budget>0 ? Math.min(100, c.spent/c.budget*100) : 0;
    const overPct = c.budget>0 ? c.spent/c.budget*100 : 0;
    const remaining = c.budget - c.spent;
    let barCls='bar-green', status='🌸 Under', sCls='status-healthy';
    if(overPct>=90){barCls='bar-red'; status='🍂 Over'; sCls='status-over';}
    else if(overPct>=70){barCls='bar-yellow'; status='⚠️ Near'; sCls='status-near';}

    const txs = STATE.transactions.filter(t=>t.category_id===c.id);
    const col = document.createElement('div');
    col.className = 'col-md-6';
    col.innerHTML = `
      <div class="card-zen p-3" data-cid="${c.id}">
        <div class="d-flex justify-content-between align-items-center">
          <h5 class="m-0" style="cursor:pointer" onclick="toggleTxs(${c.id})">
            <span style="font-size:1.4rem">${c.icon}</span> ${c.name}
          </h5>
          <div>
            <span class="status-pill ${sCls}">${status}</span>
            <button class="btn btn-sm btn-link text-warning p-1" onclick="editCat(${c.id})"><i class="bi bi-pencil"></i></button>
            <button class="btn btn-sm btn-link text-danger p-1" onclick="deleteCat(${c.id})"><i class="bi bi-trash"></i></button>
          </div>
        </div>
        <div class="mt-2 small text-muted">
          ${fmt(c.spent)} of ${fmt(c.budget)} · ${remaining>=0?fmt(remaining)+' left':fmt(-remaining)+' over'}
        </div>
        <div class="progress-thin mt-2"><div class="bar ${barCls}" style="width:${pct}%"></div></div>
        <div class="mt-3">
          <button class="btn btn-sm btn-zen" onclick="toggleAddForm(${c.id})">➕ Add Expense</button>
        </div>
        <div id="addform-${c.id}" style="display:none;background:#0d1612;border-radius:8px" class="mt-3 p-2">
          <div class="row g-2">
            <div class="col-4"><input type="number" step="0.01" class="form-control form-control-sm" id="amt-${c.id}" placeholder="Amount"></div>
            <div class="col-5"><input type="text" class="form-control form-control-sm" id="desc-${c.id}" placeholder="Description"></div>
            <div class="col-3"><input type="date" class="form-control form-control-sm" id="dt-${c.id}" value="${new Date().toISOString().slice(0,10)}"></div>
          </div>
          <button class="btn btn-zen btn-sm mt-2" onclick="addTx(${c.id})">Save</button>
        </div>
        <div id="txs-${c.id}" style="display:none" class="mt-3">
          ${txs.length===0?'<small class="text-muted">No transactions yet.</small>':
            txs.map(t=>`<div class="txn-row">
              <div><strong>${fmt(t.amount)}</strong> <span class="text-muted small">${t.description||''} · ${t.date}</span></div>
              <button class="btn btn-sm btn-link text-danger p-0" onclick="deleteTx(${t.id})"><i class="bi bi-trash"></i></button>
            </div>`).join('')}
        </div>
      </div>`;
    grid.appendChild(col);
  });
}

function toggleAddForm(cid){
  const el = document.getElementById('addform-'+cid);
  el.style.display = el.style.display==='none'?'block':'none';
}
function toggleTxs(cid){
  const el = document.getElementById('txs-'+cid);
  el.style.display = el.style.display==='none'?'block':'none';
}
async function addTx(cid){
  const amt = parseFloat(document.getElementById('amt-'+cid).value);
  const desc = document.getElementById('desc-'+cid).value;
  const dt = document.getElementById('dt-'+cid).value;
  if(!amt || amt<=0){alert('Enter a valid amount'); return;}
  await api('/api/transactions',{method:'POST', body: JSON.stringify({category_id:cid, amount:amt, description:desc, date:dt})});
  await refreshAll();
}
async function deleteTx(tid){
  if(!confirm('Delete this transaction?')) return;
  await api('/api/transactions/'+tid,{method:'DELETE'});
  await refreshAll();
}
async function deleteCat(cid){
  if(!confirm('Delete this category and all its transactions?')) return;
  await api('/api/categories/'+cid,{method:'DELETE'});
  await refreshAll();
}
async function editCat(cid){
  const c = STATE.categories.find(x=>x.id===cid);
  const name = prompt('New name', c.name);
  if(name===null) return;
  const b = prompt('New budget', c.budget);
  if(b===null) return;
  await api('/api/categories/'+cid,{method:'PUT', body: JSON.stringify({name:name, budget:parseFloat(b)})});
  await refreshAll();
}
async function addCategory(){
  const name = $('#newcat-name').value.trim();
  const budget = parseFloat($('#newcat-budget').value);
  if(!name || !budget || budget<=0){alert('Name and positive budget required.'); return;}
  await api('/api/categories',{method:'POST', body: JSON.stringify({name, budget, icon:STATE.selectedIcon})});
  $('#newcat-name').value=''; $('#newcat-budget').value='';
  await refreshAll();
}
document.querySelectorAll('.icon-pick').forEach(el=>{
  el.onclick = ()=>{
    document.querySelectorAll('.icon-pick').forEach(x=>x.classList.remove('sel'));
    el.classList.add('sel');
    STATE.selectedIcon = el.dataset.icon;
  };
});

async function loadWeek(offset){
  STATE.weekOffset = offset;
  $('#btn-thisweek').classList.toggle('active', offset===0);
  $('#btn-lastweek').classList.toggle('active', offset===1);
  const data = await api('/api/summary/weekly?offset='+offset);
  STATE.week = data.week;
  renderWeek();
}

function renderWeek(){
  const blocks = ['▁','▂','▃','▄','▅','▆','▇','█'];
  const max = Math.max(1, ...STATE.week.map(d=>d.total_spent));
  const today = new Date().toISOString().slice(0,10);
  let chart = '';
  STATE.week.forEach(d=>{
    const idx = Math.min(7, Math.floor(d.total_spent/max*7));
    chart += '  ' + blocks[idx] + '  ';
  });
  chart += '\n';
  STATE.week.forEach(d=>{
    const lbl = d.day.padEnd(4,' ');
    chart += ' ' + lbl + '';
  });
  $('#weekly-chart').textContent = chart;

  const tbody = $('#weekly-table');
  tbody.innerHTML = STATE.week.map(d=>`
    <tr class="day-col ${d.date===today?'day-today':''}" onclick="filterDay('${d.date}')">
      <td>${d.day}</td><td>${d.date}</td><td>${fmt(d.total_spent)}</td><td>${d.transactions}</td>
    </tr>`).join('');
}

function filterDay(dt){
  STATE.filterDate = (STATE.filterDate===dt)? null : dt;
  STATE.categories.forEach(c=>{
    const el = document.getElementById('txs-'+c.id);
    if(!el) return;
    if(STATE.filterDate){ el.style.display='block'; }
  });
  alert(STATE.filterDate ? `Showing transactions for ${dt} (scroll to category cards)` : 'Filter cleared');
}

async function openPrune(){
  const n = STATE.transactions.length;
  const month = new Date().toLocaleString('default',{month:'long', year:'numeric'});
  $('#prune-msg').textContent = `Pruning will archive all ${n} transactions from ${month} and reset all spend counters.`;
  new bootstrap.Modal('#pruneModal').show();
}
async function confirmPrune(){
  await api('/api/prune',{method:'POST'});
  bootstrap.Modal.getInstance($('#pruneModal')).hide();
  const tree = $('#bonsai-tree');
  tree.style.opacity='0'; tree.style.transform='scale(0.3)';
  setTimeout(async ()=>{
    await refreshAll();
    tree.style.opacity='1'; tree.style.transform='scale(1)';
  }, 1000);
}

$('#db-path').textContent = 'budgetbonsai.db';
refreshAll();
</script>
</body>
</html>
"""

@app.route('/')
def index():
    return render_template_string(INDEX_HTML)


if __name__ == '__main__':
    if not os.path.exists(DB_PATH):
        init_db()
        seed_data()
    else:
        init_db()  # ensures tables
    app.run(host='0.0.0.0', port=5000, debug=False)