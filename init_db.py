import os
import psycopg2
from werkzeug.security import generate_password_hash
from dotenv import load_dotenv

load_dotenv() # Load environment variables from .env

# Get the database connection URL from the environment
DATABASE_URL = os.getenv('DATABASE_URL')

# --- VERY IMPORTANT: Create the first admin user ---
# You will use these credentials to log in for the first time.
INITIAL_ADMIN_USERNAME = 'admin'
INITIAL_ADMIN_PASSWORD = 'supersecretpassword' # Change this in production!

def initialize_database():
    """Connects to the database, creates tables, and inserts the first admin user."""
    conn = None
    try:
        print("Connecting to the database...")
        conn = psycopg2.connect(DATABASE_URL)
        cur = conn.cursor()

        print("Creating 'users' table...")
        cur.execute('''
            DROP TABLE IF EXISTS users CASCADE;
            CREATE TABLE users (
                id SERIAL PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('admin', 'user'))
            );
        ''')

        print("Creating 'chemicals' table...")
        cur.execute('''
            DROP TABLE IF EXISTS chemicals CASCADE;
            CREATE TABLE chemicals (
                id SERIAL PRIMARY KEY,
                name TEXT NOT NULL,
                formula TEXT,
                cas_number TEXT UNIQUE,
                quantity TEXT
            );
        ''')

        print(f"Creating initial admin user: '{INITIAL_ADMIN_USERNAME}'...")
        # Hash the password for security
        password_hash = generate_password_hash(INITIAL_ADMIN_PASSWORD)
        cur.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (%s, %s, %s)",
            (INITIAL_ADMIN_USERNAME, password_hash, 'admin')
        )

        # Commit the changes to the database
        conn.commit()
        print("Database initialized successfully!")

    except psycopg2.Error as e:
        print(f"Database error: {e}")
        if conn:
            conn.rollback() # Roll back any changes if an error occurred
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()
            print("Database connection closed.")

if __name__ == '__main__':
    initialize_database()