import getpass
import mysql.connector
from werkzeug.security import generate_password_hash

host = input('MySQL host [localhost]: ').strip() or 'localhost'
user = input('MySQL user [root]: ').strip() or 'root'
db_password = getpass.getpass('MySQL password: ')
db_name = input('Database [internship_management]: ').strip() or 'internship_management'
name = input('Admin name: ').strip()
email = input('Admin email: ').strip().lower()
password = getpass.getpass('New admin password (min 8 chars): ')
if len(password) < 8:
    raise SystemExit('Password must be at least 8 characters.')

cn = mysql.connector.connect(host=host, user=user, password=db_password, database=db_name)
cur = cn.cursor()
cur.execute('SELECT id FROM users WHERE email=%s', (email,))
if cur.fetchone():
    raise SystemExit('That email already exists. Use another email or update the existing account.')
hash_value = generate_password_hash(password)
cur.execute("INSERT INTO users (name,email,password,role) VALUES (%s,%s,%s,'admin')", (name,email,hash_value))
cn.commit()
cur.close(); cn.close()
print('Admin account created successfully.')
