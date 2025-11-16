import shutil
import os

if not os.path.exists("/tmp/stock.db"):
    shutil.copy("stock.db","/tmp/stock.db")
    from flask import Flask, render_template, request, redirect, session, flash, jsonify
import sqlite3

app = Flask(__name__)
app.secret_key = 'your_secret_key'

# ---------- Database ----------
def get_db_connection():
    conn = sqlite3.connect('/tmp/stock.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    conn.execute('''CREATE TABLE IF NOT EXISTS users (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT NOT NULL UNIQUE,
                        password TEXT NOT NULL)''')
    conn.execute('''CREATE TABLE IF NOT EXISTS stock (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        name TEXT NOT NULL,
                        quantity INTEGER NOT NULL,
                        uid TEXT)''')
    conn.commit()
    # Add default user if not exists
    user = conn.execute("SELECT * FROM users WHERE username='admin'").fetchone()
    if not user:
        conn.execute("INSERT INTO users (username, password) VALUES (?, ?)", ('admin', '1234'))
        conn.commit()
    conn.close()

init_db()

# ---------- Routes ----------
@app.route('/', methods=['GET', 'POST'])
def index():
    if 'user_id' not in session:
        return redirect('/login')

    conn = get_db_connection()
    if request.method == 'POST':
        name = request.form['name']
        quantity = request.form['quantity']
        conn.execute('INSERT INTO stock (name, quantity) VALUES (?, ?)', (name, quantity))
        conn.commit()

    search = request.args.get('search', '')
    if search:
        items = conn.execute('SELECT * FROM stock WHERE name LIKE ?', ('%' + search + '%',)).fetchall()
    else:
        items = conn.execute('SELECT * FROM stock').fetchall()
    conn.close()

    return render_template('index.html', items=items, username=session['username'])

@app.route('/edit/<int:item_id>', methods=['POST'])
def edit(item_id):
    if 'user_id' not in session:
        return redirect('/login')

    name = request.form['name']
    quantity = request.form['quantity']

    conn = get_db_connection()
    conn.execute('UPDATE stock SET name=?, quantity=? WHERE id=?', (name, quantity, item_id))
    conn.commit()
    conn.close()
    return redirect('/')

@app.route('/delete/<int:item_id>')
def delete(item_id):
    if 'user_id' not in session:
        return redirect('/login')

    conn = get_db_connection()
    conn.execute('DELETE FROM stock WHERE id=?', (item_id,))
    conn.commit()
    conn.close()
    return redirect('/')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE username=? AND password=?', (username, password)).fetchone()
        conn.close()

        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            return redirect('/')
        else:
            flash("Invalid credentials! Try again.")
            return redirect('/login')

    return render_template('index.html', login=True)

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

# ---------- UID-Based Update API ----------
@app.route('/update_item', methods=['POST'])
def update_item():
    data = request.get_json()
    if not data or 'uid' not in data:
        return jsonify({'status': 'error', 'msg': 'No UID received'}), 400

    uid = data['uid'].strip()
    conn = get_db_connection()
    c = conn.cursor()

    # Ensure 'uid' column exists (skip if already added)
    try:
        c.execute("ALTER TABLE stock ADD COLUMN uid TEXT")
        conn.commit()
    except sqlite3.OperationalError:
        pass  # Column already exists

    # Check if UID already linked with an item
    c.execute("SELECT id, name, quantity FROM stock WHERE uid = ?", (uid,))
    row = c.fetchone()

    if row:
        # Item found, update quantity (toggle logic)
        item_id, name, qty = row
        new_qty = qty + 1 if qty < 100 else 0
        c.execute("UPDATE stock SET quantity = ? WHERE id = ?", (new_qty, item_id))
        conn.commit()
        conn.close()
        return jsonify({'status': 'ok', 'action': 'updated', 'name': name, 'quantity': new_qty})
    else:
        conn.close()
        return jsonify({'status': 'unknown', 'msg': 'UID not linked', 'uid': uid})

# ---------- Run App ----------
if __name__ == '__main__':
    app.run(debug=True)

