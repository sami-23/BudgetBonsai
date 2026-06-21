# 🌳 BudgetBonsai

> *Your finances, growing beautifully — one branch at a time.*

---

## 📖 About

BudgetBonsai is a personal finance dashboard that turns your spending habits into a living, breathing ASCII bonsai tree. The healthier your budget, the fuller and more beautiful your tree becomes — blossoms bloom when you stay under budget, and leaves fall when you overspend. It's the most satisfying way to finally care about where your money goes.

---

## ✨ Features

- 🌸 **Animated ASCII Bonsai Tree** — a dynamic tree that reflects your overall budget health in real time
- 🌿 **Per-Category Branches** — each spending category gets its own branch; healthy spending = lush leaves
- 🍂 **Falling Leaves on Overspend** — visual feedback when a category exceeds its budget
- ✿ **Blossoms for Under-Budget Categories** — rewarding symbols appear when you come in under target
- 📊 **Weekly Summary View** — see your spending trends at a glance across the past 7 days
- 🗂️ **Category Breakdown** — detailed view of budgets, spending, and percentage used per category
- ✂️ **Prune Action** — a satisfying one-click reset that archives and clears your monthly data
- 💾 **Lightweight SQLite Backend** — zero-config local storage, no external database needed

---

## 🚀 Installation & Running

> **Prerequisites:** Python 3.9+ and `pip`

```bash
# 1. Clone the repository
git clone https://github.com/sami-23/BudgetBonsai.git
cd BudgetBonsai

# 2. (Recommended) Create and activate a virtual environment
python -m venv venv
source venv/bin/activate        # macOS/Linux
venv\Scripts\activate           # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the app
python server.py
```

Then open your browser and visit **[http://localhost:5000](http://localhost:5000)**

> 💡 On first run, the database is automatically initialised and seeded with sample categories so you can explore right away.

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| **Backend** | [Flask](https://flask.palletsprojects.com/) 3.x |
| **Database** | [SQLite3](https://www.sqlite.org/) (via Python stdlib) |
| **Templating** | [Jinja2](https://jinja.palletsprojects.com/) |
| **Language** | Python 3.9+ |
| **Frontend** | HTML/CSS + ASCII art rendering |

---

## 📸 Screenshot

![Screenshot](screenshot.png)

---

## 🙌 Credits

Built by **Sami Malik** using **Claude** (Anthropic) + **GPT-4o** (OpenAI) via [Project Factory](https://github.com/sami-23)