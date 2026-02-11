from flask import Flask, render_template, request, redirect, url_for, session, flash
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'your_secret_key_here_change_this'
app.config['UPLOAD_FOLDER'] = 'static/uploads/artworks'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Database connection
def get_db_connection():
    return mysql.connector.connect(
        host='localhost',
        user='root',  # Change this to your MySQL username
        password='',  # Change this to your MySQL password
        database='art_gallery'
    )

# Home Page
@app.route('/')
def index():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM artworks ORDER BY created_at DESC LIMIT 12")
    artworks = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('index.html', artworks=artworks)

# Customer Registration
@app.route('/customer/register', methods=['GET', 'POST'])
def customer_register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        phone = request.form['phone']
        
        hashed_password = generate_password_hash(password)
        
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO customers (name, email, password, phone) VALUES (%s, %s, %s, %s)",
                (name, email, hashed_password, phone)
            )
            conn.commit()
            cursor.close()
            conn.close()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('customer_login'))
        except mysql.connector.IntegrityError:
            flash('Email already registered!', 'danger')
    
    return render_template('customer_register.html')

# Artist Registration
@app.route('/artist/register', methods=['GET', 'POST'])
def artist_register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        phone = request.form['phone']
        bio = request.form['bio']
        
        hashed_password = generate_password_hash(password)
        
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO artists (name, email, password, phone, bio) VALUES (%s, %s, %s, %s, %s)",
                (name, email, hashed_password, phone, bio)
            )
            conn.commit()
            cursor.close()
            conn.close()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('artist_login'))
        except mysql.connector.IntegrityError:
            flash('Email already registered!', 'danger')
    
    return render_template('artist_register.html')

# Customer Login
@app.route('/customer/login', methods=['GET', 'POST'])
def customer_login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM customers WHERE email = %s", (email,))
        customer = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if customer and check_password_hash(customer['password'], password):
            session['customer_id'] = customer['id']
            session['customer_name'] = customer['name']
            session['user_type'] = 'customer'
            flash('Login successful!', 'success')
            return redirect(url_for('customer_dashboard'))
        else:
            flash('Invalid email or password!', 'danger')
    
    return render_template('customer_login.html')

# Artist Login
@app.route('/artist/login', methods=['GET', 'POST'])
def artist_login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM artists WHERE email = %s", (email,))
        artist = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if artist and check_password_hash(artist['password'], password):
            session['artist_id'] = artist['id']
            session['artist_name'] = artist['name']
            session['user_type'] = 'artist'
            flash('Login successful!', 'success')
            return redirect(url_for('artist_dashboard'))
        else:
            flash('Invalid email or password!', 'danger')
    
    return render_template('artist_login.html')

# Customer Dashboard
@app.route('/customer/dashboard')
def customer_dashboard():
    if 'customer_id' not in session:
        return redirect(url_for('customer_login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Get customer profile
    cursor.execute("SELECT * FROM customers WHERE id = %s", (session['customer_id'],))
    customer = cursor.fetchone()
    
    # Get customer orders
    cursor.execute("""
        SELECT o.*, a.title, a.image_url 
        FROM orders o 
        JOIN artworks a ON o.artwork_id = a.id 
        WHERE o.customer_id = %s 
        ORDER BY o.created_at DESC
    """, (session['customer_id'],))
    orders = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('customer_dashboard.html', customer=customer, orders=orders)

# Artist Dashboard
@app.route('/artist/dashboard')
def artist_dashboard():
    if 'artist_id' not in session:
        return redirect(url_for('artist_login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # Get artist artworks
    cursor.execute("SELECT * FROM artworks WHERE artist_id = %s ORDER BY created_at DESC", 
                   (session['artist_id'],))
    artworks = cursor.fetchall()
    
    # Get customer orders for this artist
    cursor.execute("""
        SELECT o.*, c.name as customer_name, c.email as customer_email, a.title 
        FROM orders o 
        JOIN customers c ON o.customer_id = c.id 
        JOIN artworks a ON o.artwork_id = a.id 
        WHERE a.artist_id = %s 
        ORDER BY o.created_at DESC
    """, (session['artist_id'],))
    orders = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('artist_dashboard.html', artworks=artworks, orders=orders)

# Add New Artwork (Artist)
@app.route('/artist/add-artwork', methods=['POST'])
def add_artwork():
    if 'artist_id' not in session:
        return redirect(url_for('artist_login'))
    
    title = request.form['title']
    description = request.form['description']
    price = request.form['price']
    category = request.form['category']
    
    if 'image' not in request.files:
        flash('No image uploaded!', 'danger')
        return redirect(url_for('artist_dashboard'))
    
    file = request.files['image']
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        filename = f"{session['artist_id']}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        image_url = f"/static/uploads/artworks/{filename}"
        
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO artworks (artist_id, title, description, price, category, image_url) VALUES (%s, %s, %s, %s, %s, %s)",
            (session['artist_id'], title, description, price, category, image_url)
        )
        conn.commit()
        cursor.close()
        conn.close()
        
        flash('Artwork added successfully!', 'success')
    else:
        flash('Invalid file format!', 'danger')
    
    return redirect(url_for('artist_dashboard'))

# Order Form
@app.route('/order/<int:artwork_id>', methods=['GET', 'POST'])
def order_form(artwork_id):
    if 'customer_id' not in session:
        return redirect(url_for('customer_login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM artworks WHERE id = %s", (artwork_id,))
    artwork = cursor.fetchone()
    
    if request.method == 'POST':
        address = request.form['address']
        city = request.form['city']
        state = request.form['state']
        pincode = request.form['pincode']
        phone = request.form['phone']
        
        cursor.execute(
            """INSERT INTO orders (customer_id, artwork_id, address, city, state, pincode, phone, total_amount, status) 
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (session['customer_id'], artwork_id, address, city, state, pincode, phone, artwork['price'], 'Pending')
        )
        conn.commit()
        order_id = cursor.lastrowid
        cursor.close()
        conn.close()
        
        return redirect(url_for('payment', order_id=order_id))
    
    cursor.close()
    conn.close()
    
    return render_template('order_form.html', artwork=artwork)

# Payment Page
@app.route('/payment/<int:order_id>')
def payment(order_id):
    if 'customer_id' not in session:
        return redirect(url_for('customer_login'))
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT o.*, a.title, a.image_url 
        FROM orders o 
        JOIN artworks a ON o.artwork_id = a.id 
        WHERE o.id = %s AND o.customer_id = %s
    """, (order_id, session['customer_id']))
    order = cursor.fetchone()
    cursor.close()
    conn.close()
    
    if not order:
        flash('Order not found!', 'danger')
        return redirect(url_for('customer_dashboard'))
    
    return render_template('payment.html', order=order)

# Confirm Payment - UPDATED to redirect back to payment page with success screen
@app.route('/confirm-payment/<int:order_id>', methods=['POST'])
def confirm_payment(order_id):
    if 'customer_id' not in session:
        return redirect(url_for('customer_login'))
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE orders SET status = %s, payment_status = %s WHERE id = %s AND customer_id = %s",
        ('Confirmed', 'Paid', order_id, session['customer_id'])
    )
    conn.commit()
    cursor.close()
    conn.close()
    
    # CHANGED: Redirect back to payment page to show success screen
    # Instead of going to dashboard
    return redirect(url_for('payment', order_id=order_id))

# Logout
@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully!', 'success')
    return redirect(url_for('index'))

if __name__ == '__main__':
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    app.run(debug=True)