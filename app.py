import os
import psycopg2
from functools import wraps
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash, check_password_hash
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user

# --- App Configuration ---
load_dotenv()
app = Flask(__name__)
app.config['SECRET_KEY'] = 'https://ep-green-wind-a144xog7.apirest.ap-southeast-1.aws.neon.tech/neondb/rest/v1' # Change this!
DATABASE_URL = os.getenv('DATABASE_URL')

# --- Flask-Login Setup ---
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login' # Redirect to login page if user is not authenticated

# --- Database Connection Helper ---
def get_db_connection():
    """Establishes a connection to the database."""
    conn = psycopg2.connect(DATABASE_URL)
    return conn

# --- User Model for Flask-Login ---
class User(UserMixin):
    def __init__(self, id, username, role):
        self.id = id
        self.username = username
        self.role = role

@login_manager.user_loader
def load_user(user_id):
    """Loads a user from the database for the session."""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, username, role FROM users WHERE id = %s", (user_id,))
    user_data = cur.fetchone()
    cur.close()
    conn.close()
    if user_data:
        return User(id=user_data[0], username=user_data[1], role=user_data[2])
    return None

# --- Custom Decorator for Admin-Only Routes ---
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash("You do not have permission to access this page.", "danger")
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# --- Routes ---

@app.route('/', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard' if current_user.role == 'user' else 'admin_dashboard'))

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT id, username, password_hash, role FROM users WHERE username = %s", (username,))
        user_data = cur.fetchone()
        cur.close()
        conn.close()

        if user_data and check_password_hash(user_data[2], password):
            user = User(id=user_data[0], username=user_data[1], role=user_data[3])
            login_user(user)
            flash('Logged in successfully!', 'success')
            if user.role == 'admin':
                return redirect(url_for('admin_dashboard'))
            else:
                return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password.', 'danger')
            
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    if current_user.role == 'admin':
        return redirect(url_for('admin_dashboard'))
        
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, name, formula, cas_number, quantity FROM chemicals ORDER BY name;")
    chemicals = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('user_dashboard.html', chemicals=chemicals)

@app.route('/admin')
@login_required
@admin_required
def admin_dashboard():
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Fetch chemicals
    cur.execute("SELECT id, name, formula, cas_number, quantity FROM chemicals ORDER BY name;")
    chemicals = cur.fetchall()
    
    # Fetch users
    cur.execute("SELECT id, username, role FROM users ORDER BY username;")
    users = cur.fetchall()
    
    cur.close()
    conn.close()
    return render_template('admin_dashboard.html', chemicals=chemicals, users=users)

@app.route('/admin/add_chemical', methods=['POST'])
@login_required
@admin_required
def add_chemical():
    name = request.form['name']
    formula = request.form['formula']
    cas_number = request.form['cas_number']
    quantity = request.form['quantity']

    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO chemicals (name, formula, cas_number, quantity) VALUES (%s, %s, %s, %s)",
            (name, formula, cas_number, quantity)
        )
        conn.commit()
        flash(f"Chemical '{name}' added successfully!", 'success')
    except psycopg2.Error as e:
        flash(f"Error adding chemical: {e}", 'danger')
    finally:
        cur.close()
        conn.close()
        
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/delete_chemical/<int:chemical_id>', methods=['POST'])
@login_required
@admin_required
def delete_chemical(chemical_id):
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("DELETE FROM chemicals WHERE id = %s", (chemical_id,))
        conn.commit()
        flash('Chemical deleted successfully!', 'success')
    except psycopg2.Error as e:
        flash(f"Error deleting chemical: {e}", 'danger')
    finally:
        cur.close()
        conn.close()

    return redirect(url_for('admin_dashboard'))

@app.route('/admin/add_user', methods=['POST'])
@login_required
@admin_required
def add_user():
    username = request.form['username']
    password = request.form['password']
    role = request.form['role']
    
    if not username or not password or not role:
        flash('All fields are required.', 'warning')
        return redirect(url_for('admin_dashboard'))
        
    password_hash = generate_password_hash(password)
    
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (%s, %s, %s)",
            (username, password_hash, role)
        )
        conn.commit()
        flash(f"User '{username}' created successfully!", 'success')
    except psycopg2.Error as e:
        flash(f"Error creating user (username may already exist): {e}", 'danger')
    finally:
        cur.close()
        conn.close()
        
    return redirect(url_for('admin_dashboard'))


if __name__ == '__main__':
    app.run(debug=True)