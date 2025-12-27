from flask import Flask, render_template, request, redirect, session, flash
from flask_mail import Mail, Message
import mysql.connector
import bcrypt
import random
import config
import os
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = config.SECRET_KEY

# ---------------- EMAIL CONFIGURATION ----------------
app.config['MAIL_SERVER'] = config.MAIL_SERVER
app.config['MAIL_PORT'] = config.MAIL_PORT
app.config['MAIL_USE_TLS'] = config.MAIL_USE_TLS
app.config['MAIL_USERNAME'] = config.MAIL_USERNAME
app.config['MAIL_PASSWORD'] = config.MAIL_PASSWORD

mail = Mail(app)

# ---------------- DB CONNECTION ----------------
def get_db_connection():
    return mysql.connector.connect(
        host=config.DB_HOST,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        database=config.DB_NAME
    )

# =====================================================
# HOME
# =====================================================
@app.route('/')
def home():
    return render_template("home.html")

# =====================================================
# ADMIN SIGNUP + LOGIN + RESET
# =====================================================
@app.route('/admin-signup', methods=['GET', 'POST'])
def admin_signup():
    # NOTE: you are only showing signup page for now
    return render_template("admin/admin_signup.html")

@app.route('/verify-otp', methods=['GET'])
def verify_otp_page():
    return render_template("admin/verify_otp.html")

@app.route('/verify-otp', methods=['POST'])
def verify_otp_submit():

    user_otp = request.form['otp']
    password = request.form['password']

    if str(session.get('otp')) != str(user_otp):
        flash("Incorrect OTP!", "danger")
        return redirect('/verify-otp')

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO admin (name, email, password) VALUES (%s, %s, %s)",
        (session['signup_name'], session['signup_email'], password)
    )
    conn.commit()
    cursor.close()
    conn.close()

    session.clear()

    flash("Admin registered successfully!", "success")
    return redirect('/admin-login')

@app.route('/admin-login', methods=['GET', 'POST'])
def admin_login():

    if request.method == 'GET':
        return render_template("admin/admin_login.html")

    email = request.form['email']
    password = request.form['password']

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM admin WHERE email=%s", (email,))
    admin = cursor.fetchone()
    cursor.close()
    conn.close()

    if admin is None:
        flash("Email not registered!", "danger")
        return redirect('/admin-login')

    if admin['password'] != password:
        flash("Incorrect password!", "danger")
        return redirect('/admin-login')

    session['admin_id'] = admin['admin_id']
    session['admin_name'] = admin['name']

    flash("Login Successful!", "success")
    return redirect('/admin-dashboard')

@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():

    if request.method == 'GET':
        return render_template("admin/forgot_password.html")

    email = request.form['email']

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT admin_id FROM admin WHERE email=%s", (email,))
    user = cursor.fetchone()
    cursor.close()
    conn.close()

    if not user:
        flash("Email not registered!", "danger")
        return redirect('/forgot-password')

    # Generate OTP
    otp = random.randint(100000, 999999)
    session['reset_email'] = email
    session['reset_otp'] = otp

    # Send OTP Email
    msg = Message(
        subject="SmartCart Admin Password Reset OTP",
        sender=config.MAIL_USERNAME,
        recipients=[email]
    )
    msg.body = f"Your password reset OTP is: {otp}"
    mail.send(msg)

    flash("OTP has been sent to your email!", "success")
    return redirect('/reset-password')

@app.route('/reset-password', methods=['GET', 'POST'])
def reset_password():

    if request.method == 'GET':
        return render_template("admin/reset_password.html")

    user_otp = request.form['otp']
    new_password = request.form['new_password']

    # OTP mismatch
    if str(session.get('reset_otp')) != str(user_otp):
        flash("Invalid OTP!", "danger")
        return redirect('/reset-password')

    email = session.get('reset_email')

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE admin SET password=%s WHERE email=%s",
                   (new_password, email))
    conn.commit()
    cursor.close()
    conn.close()

    # Clear reset session
    session.pop('reset_email', None)
    session.pop('reset_otp', None)

    flash("Password reset successful! Please login with new password.", "success")
    return redirect('/admin-login')

@app.route('/admin-dashboard')
def admin_dashboard():

    if 'admin_id' not in session:
        flash("Please login!", "danger")
        return redirect('/admin-login')

    return render_template("admin/dashboard.html", admin_name=session['admin_name'])

@app.route('/admin-logout')
def admin_logout():
    session.clear()
    flash("Logged out!", "success")
    return redirect('/admin-login')

# =====================================================
# STATIC PAGES
# =====================================================
@app.route('/about')
def about_page():
    return render_template("about.html")

@app.route('/contact')
def contact_page():
    return render_template("contact.html")

# =====================================================
# FILE UPLOAD SETTINGS
# =====================================================
UPLOAD_FOLDER = 'static/uploads/product_images'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

ADMIN_UPLOAD_FOLDER = 'static/uploads/admin_profiles'
app.config['ADMIN_UPLOAD_FOLDER'] = ADMIN_UPLOAD_FOLDER

# =====================================================
# ADMIN – PRODUCT CRUD
# =====================================================
@app.route('/admin/add-item', methods=['GET'])
def add_item_page():

    if 'admin_id' not in session:
        flash("Please login first!", "danger")
        return redirect('/admin-login')

    return render_template("admin/add_item.html")

@app.route('/admin/add-item', methods=['POST'])
def add_item():

    if 'admin_id' not in session:
        flash("Please login first!", "danger")
        return redirect('/admin-login')

    name = request.form['name']
    description = request.form['description']
    category = request.form['category']
    price = request.form['price']
    image_file = request.files['image']

    if image_file.filename == "":
        flash("Please upload a product image!", "danger")
        return redirect('/admin/add-item')

    filename = secure_filename(image_file.filename)
    image_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    image_file.save(image_path)

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO products (name, description, category, price, image) VALUES (%s, %s, %s, %s, %s)",
        (name, description, category, price, filename)
    )
    conn.commit()
    cursor.close()
    conn.close()

    flash("Product added successfully!", "success")
    return redirect('/admin/add-item')

@app.route('/admin/item-list')
def admin_item_list():

    if 'admin_id' not in session:
        flash("Please login first!", "danger")
        return redirect('/admin-login')

    search = request.args.get("search", "")
    category = request.args.get("category", "")

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    query = "SELECT * FROM products WHERE 1=1"
    values = []

    if search:
        query += " AND name LIKE %s"
        values.append("%" + search + "%")

    if category:
        query += " AND category = %s"
        values.append(category)

    cursor.execute(query, values)
    products = cursor.fetchall()

    cursor.execute("SELECT DISTINCT category FROM products")
    categories = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "admin/item_list.html",
        products=products,
        categories=categories,
        search=search,
        selected_category=category
    )

@app.route('/admin/view-item/<int:item_id>')
def view_item(item_id):

    if 'admin_id' not in session:
        flash("Please login first!", "danger")
        return redirect('/admin-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM products WHERE product_id = %s", (item_id,))
    product = cursor.fetchone()
    cursor.close()
    conn.close()

    if not product:
        flash("Product not found!", "danger")
        return redirect('/admin/item-list')

    return render_template("admin/view_item.html", product=product)

@app.route('/admin/update-item/<int:item_id>', methods=['GET'])
def update_item_page(item_id):

    if 'admin_id' not in session:
        flash("Please login!", "danger")
        return redirect('/admin-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM products WHERE product_id = %s", (item_id,))
    product = cursor.fetchone()
    cursor.close()
    conn.close()

    if not product:
        flash("Product not found!", "danger")
        return redirect('/admin/item-list')

    return render_template("admin/update_item.html", product=product)

@app.route('/admin/update-item/<int:item_id>', methods=['POST'])
def update_item(item_id):

    if 'admin_id' not in session:
        flash("Please login!", "danger")
        return redirect('/admin-login')

    name = request.form['name']
    description = request.form['description']
    category = request.form['category']
    price = request.form['price']
    new_image = request.files['image']

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM products WHERE product_id = %s", (item_id,))
    product = cursor.fetchone()

    if not product:
        flash("Product not found!", "danger")
        return redirect('/admin/item-list')

    old_image_name = product['image']

    if new_image and new_image.filename != "":
        new_filename = secure_filename(new_image.filename)
        new_image_path = os.path.join(app.config['UPLOAD_FOLDER'], new_filename)
        new_image.save(new_image_path)

        old_image_path = os.path.join(app.config['UPLOAD_FOLDER'], old_image_name)
        if os.path.exists(old_image_path):
            os.remove(old_image_path)

        final_image_name = new_filename
    else:
        final_image_name = old_image_name

    cursor.execute("""
        UPDATE products
        SET name=%s, description=%s, category=%s, price=%s, image=%s
        WHERE product_id=%s
    """, (name, description, category, price, final_image_name, item_id))

    conn.commit()
    cursor.close()
    conn.close()

    flash("Product updated successfully!", "success")
    return redirect('/admin/item-list')

# =====================================================
# ADMIN PROFILE
# =====================================================
@app.route('/admin/profile', methods=['GET'])
def admin_profile():

    if 'admin_id' not in session:
        flash("Please login!", "danger")
        return redirect('/admin-login')

    admin_id = session['admin_id']

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM admin WHERE admin_id = %s", (admin_id,))
    admin = cursor.fetchone()
    cursor.close()
    conn.close()

    return render_template("admin/admin_profile.html", admin=admin)

@app.route('/admin/profile', methods=['POST'])
def admin_profile_update():

    if 'admin_id' not in session:
        flash("Please login!", "danger")
        return redirect('/admin-login')

    admin_id = session['admin_id']

    name = request.form['name']
    email = request.form['email']
    new_password = request.form['password']
    new_image = request.files['profile_image']

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM admin WHERE admin_id = %s", (admin_id,))
    admin = cursor.fetchone()

    old_image_name = admin['profile_image']

    if new_password:
        hashed_password = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt())
    else:
        hashed_password = admin['password']

    if new_image and new_image.filename != "":
        new_filename = secure_filename(new_image.filename)
        image_path = os.path.join(app.config['ADMIN_UPLOAD_FOLDER'], new_filename)
        new_image.save(image_path)

        if old_image_name:
            old_image_path = os.path.join(app.config['ADMIN_UPLOAD_FOLDER'], old_image_name)
            if os.path.exists(old_image_path):
                os.remove(old_image_path)

        final_image_name = new_filename
    else:
        final_image_name = old_image_name

    cursor.execute("""
        UPDATE admin
        SET name=%s, email=%s, password=%s, profile_image=%s
        WHERE admin_id=%s
    """, (name, email, hashed_password, final_image_name, admin_id))

    conn.commit()
    cursor.close()
    conn.close()

    session['admin_name'] = name
    session['admin_email'] = email

    flash("Profile updated successfully!", "success")
    return redirect('/admin/profile')

# =====================================================
# USER AUTH
# =====================================================
@app.route('/user-register', methods=['GET', 'POST'])
def user_register():

    if request.method == 'GET':
        return render_template("user/user_register.html")

    name = request.form['name']
    email = request.form['email']
    password = request.form['password']

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
    existing_user = cursor.fetchone()

    if existing_user:
        flash("Email already registered!", "danger")
        return redirect('/user-register')

    hashed_password = bcrypt.hashpw(password.encode(), bcrypt.gensalt())

    cursor.execute(
        "INSERT INTO users (name, email, password) VALUES (%s, %s, %s)",
        (name, email, hashed_password)
    )
    conn.commit()
    cursor.close()
    conn.close()

    flash("Registration successful!", "success")
    return redirect('/user-login')


@app.route('/user-login', methods=['GET', 'POST'])
def user_login():

    if request.method == 'GET':
        return render_template("user/user_login.html")

    email = request.form['email']
    password = request.form['password']

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
    user = cursor.fetchone()

    cursor.close()
    conn.close()

    if not user:
        flash("Email not found!", "danger")
        return redirect('/user-login')

    if not bcrypt.checkpw(password.encode(), user['password'].encode()):
        flash("Incorrect password!", "danger")
        return redirect('/user-login')

    session['user_id'] = user['user_id']
    session['user_name'] = user['name']
    session['user_email'] = user['email']
    session['cart_count'] = 0

    flash("Login successful!", "success")
    return redirect('/user-dashboard')


@app.route('/user-dashboard')
def user_dashboard():

    if 'user_id' not in session:
        return redirect('/user-login')

    return render_template("user/user_home.html")


@app.route('/user-logout')
def user_logout():

    session.clear()
    flash("Logged out successfully!", "success")
    return redirect('/user-login')


# =====================================================
# PRODUCT LIST / SEARCH / FILTER
# =====================================================
@app.route('/user/products')
def user_products():

    if 'user_id' not in session:
        return redirect('/user-login')

    search = request.args.get("search", "")
    category = request.args.get("category", "")

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    query = "SELECT * FROM products WHERE 1=1"
    params = []

    if search:
        query += " AND name LIKE %s"
        params.append("%" + search + "%")

    if category:
        query += " AND category=%s"
        params.append(category)

    cursor.execute(query, params)
    products = cursor.fetchall()

    cursor.execute("SELECT DISTINCT category FROM products")
    categories = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "user/user_products.html",
        products=products,
        categories=categories,
        search=search,
        selected_category=category
    )


@app.route('/user/view-product/<int:product_id>')
def user_view_product(product_id):

    if 'user_id' not in session:
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM products WHERE product_id=%s", (product_id,))
    product = cursor.fetchone()

    cursor.close()
    conn.close()

    if not product:
        flash("Product not found!", "danger")
        return redirect('/user/products')

    return render_template("user/user_view_product.html", product=product)


# =====================================================
# ADD TO CART
# =====================================================
@app.route('/user/add-to-cart/<int:product_id>')
def user_add_to_cart(product_id):

    if 'user_id' not in session:
        return redirect('/user-login')

    qty = int(request.args.get("qty", 1))

    cart = session.get('cart', {})
    cart[str(product_id)] = cart.get(str(product_id), 0) + qty

    session['cart'] = cart
    session['cart_count'] = sum(cart.values())

    flash("Added to cart!", "success")
    return redirect('/user/products')


# =====================================================
# VIEW CART
# =====================================================
@app.route('/user/cart')
def user_cart():

    if 'user_id' not in session:
        return redirect('/user-login')

    cart = session.get('cart', {})

    if not cart:
        session['cart_count'] = 0
        return render_template("user/cart.html", products=None, total=0)

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    ids = list(cart.keys())
    placeholders = ",".join(['%s'] * len(ids))

    cursor.execute(f"SELECT * FROM products WHERE product_id IN ({placeholders})", ids)
    db_products = cursor.fetchall()

    cursor.close()
    conn.close()

    products = []
    total = 0

    for p in db_products:
        qty = cart[str(p['product_id'])]
        p['qty'] = qty
        p['total'] = qty * p['price']
        total += p['total']
        products.append(p)

    return render_template("user/cart.html", products=products, total=total)


# =====================================================
# UPDATE CART (+ / -)
# =====================================================
@app.route('/user/update-cart/<int:product_id>', methods=['POST'])
def update_cart(product_id):

    pid = str(product_id)
    change = int(request.form['change'])

    if pid not in session.get('cart', {}):
        return redirect('/user/cart')

    new_qty = session['cart'][pid] + change
    session['cart'][pid] = max(1, new_qty)

    session['cart_count'] = sum(session['cart'].values())

    return redirect('/user/cart')


# =====================================================
# REMOVE FROM CART
# =====================================================
@app.route('/user/remove-cart/<int:product_id>')
def remove_cart(product_id):

    pid = str(product_id)

    if pid in session.get('cart', {}):
        session['cart'].pop(pid)

    session['cart_count'] = sum(session.get('cart', {}).values())

    return redirect('/user/cart')


# =====================================================
# CHECKOUT + PLACE ORDER
# =====================================================
@app.route('/user/checkout', methods=['GET'])
def checkout():

    if 'user_id' not in session:
        return redirect('/user-login')

    cart = session.get('cart', {})

    if not cart:
        flash("Your cart is empty!", "danger")
        return redirect('/user/cart')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    product_ids = list(cart.keys())
    placeholders = ",".join(["%s"] * len(product_ids))

    cursor.execute(
        f"SELECT * FROM products WHERE product_id IN ({placeholders})",
        product_ids
    )
    products = cursor.fetchall()

    cursor.close()
    conn.close()

    # CALCULATE TOTAL
    total = sum(cart[str(p['product_id'])] * p['price'] for p in products)

    # Convert Decimal → integer paise
    amount_paise = int(float(total) * 100)

    # Create Razorpay Order
    razorpay_order = razorpay_client.order.create({
        "amount": amount_paise,
        "currency": "INR",
        "payment_capture": 1
    })

    order_id = razorpay_order["id"]

    # Store in session
    session["razorpay_order"] = {
        "order_id": order_id,
        "amount": float(total)
    }

    return render_template(
        "user/checkout.html",
        products=products,
        cart=cart,
        total=total,
        razorpay_key=config.RAZORPAY_KEY_ID,
        razorpay_order_id=order_id
    )




# =====================================================
# ORDER SUMMARY
# =====================================================
@app.route('/user/order-summary/<int:order_id>')
def order_summary(order_id):

    if 'user_id' not in session:
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM orders WHERE order_id=%s AND user_id=%s",
                   (order_id, session['user_id']))
    order = cursor.fetchone()

    cursor.execute("""
        SELECT oi.quantity, p.name, p.image, p.price
        FROM order_items oi
        JOIN products p ON oi.product_id = p.product_id
        WHERE oi.order_id=%s
    """, (order_id,))
    items = cursor.fetchall()

    cursor.close()
    conn.close()

    total = sum(i['price'] * i['quantity'] for i in items)

    return render_template("user/order_summary.html",
                           order=order, items=items, total=total)


# =====================================================
# MY ORDERS
# =====================================================
@app.route('/user/orders')
def user_orders():

    if 'user_id' not in session:
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Fetch all orders of user
    cursor.execute("""
        SELECT * FROM orders
        WHERE user_id = %s
        ORDER BY order_date DESC
    """, (session['user_id'],))
    orders = cursor.fetchall()

    # Now calculate total for each order
    for order in orders:
        cursor.execute("""
            SELECT p.price, oi.quantity
            FROM order_items oi
            JOIN products p ON oi.product_id = p.product_id
            WHERE oi.order_id = %s
        """, (order['order_id'],))

        items = cursor.fetchall()
        order['total_amount'] = sum(i['price'] * i['quantity'] for i in items)

    cursor.close()
    conn.close()

    return render_template("user/orders.html", orders=orders)



# =====================================================
# WISHLIST
# =====================================================
@app.route('/user/add-wishlist/<int:product_id>')
def add_wishlist(product_id):

    if 'user_id' not in session:
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM wishlist WHERE user_id=%s AND product_id=%s",
                   (session['user_id'], product_id))
    exists = cursor.fetchone()

    if not exists:
        cursor.execute("""
            INSERT INTO wishlist (user_id, product_id)
            VALUES (%s, %s)
        """, (session['user_id'], product_id))
        conn.commit()

    cursor.close()
    conn.close()

    flash("❤️ Added to wishlist", "success")
    return redirect('/user/products')


@app.route('/user/wishlist')
def wishlist_page():

    if 'user_id' not in session:
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT w.product_id, p.name, p.price, p.image
        FROM wishlist w
        JOIN products p ON w.product_id = p.product_id
        WHERE w.user_id=%s
    """, (session['user_id'],))
    items = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template("user/wishlist.html", items=items)


@app.route('/user/wishlist/remove/<int:product_id>')
def remove_wishlist(product_id):

    if 'user_id' not in session:
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM wishlist WHERE user_id=%s AND product_id=%s",
                   (session['user_id'], product_id))

    conn.commit()
    cursor.close()
    conn.close()

    flash("Removed from wishlist ❌", "success")
    return redirect('/user/wishlist')



# =====================================================
# USER PROFILE
# =====================================================
@app.route('/user/profile')
def user_profile():

    if 'user_id' not in session:
        return redirect('/user-login')

    return render_template(
        "user/profile.html",
        name=session['user_name'],
        email=session['user_email']
    )

@app.route('/user/addresses')
def user_addresses():

    if 'user_id' not in session:
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM user_addresses WHERE user_id=%s",
                   (session['user_id'],))
    addresses = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template("user/addresses.html", addresses=addresses)

@app.route('/user/add-address', methods=['POST'])
def add_address():

    if 'user_id' not in session:
        return redirect('/user-login')

    full_name = request.form['full_name']
    phone = request.form['phone']
    address = request.form['address']
    city = request.form['city']
    state = request.form['state']
    pincode = request.form['pincode']

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO user_addresses (user_id, full_name, phone, address, city, state, pincode)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    """, (session['user_id'], full_name, phone, address, city, state, pincode))

    conn.commit()
    cursor.close()
    conn.close()

    flash("Address added successfully!", "success")
    return redirect('/user/addresses')

@app.route('/user/delete-address/<int:id>')
def delete_address(id):

    if 'user_id' not in session:
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM user_addresses WHERE id=%s AND user_id=%s",
                   (id, session['user_id']))

    conn.commit()
    cursor.close()
    conn.close()

    flash("Address removed!", "success")
    return redirect('/user/addresses')

import razorpay

razorpay_client = razorpay.Client(
    auth=(config.RAZORPAY_KEY_ID, config.RAZORPAY_KEY_SECRET)
)
@app.route('/user/payment-success')
def payment_success():

    payment_id = request.args.get("payment_id")
    order_id = request.args.get("order_id")
    signature = request.args.get("signature")

    params = {
        "razorpay_order_id": order_id,
        "razorpay_payment_id": payment_id,
        "razorpay_signature": signature
    }

    try:
        razorpay_client.utility.verify_payment_signature(params)
    except:
        flash("Payment verification failed!", "danger")
        return redirect('/user/cart')

    # Save order in DB
    user_id = session['user_id']
    cart = session.get("cart", {})

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        INSERT INTO orders (user_id, name, address, phone)
        VALUES (%s, %s, %s, %s)
    """, (user_id, "Online Payment", "Address Saved", "PhoneSaved"))

    new_order_id = cursor.lastrowid

    for pid, qty in cart.items():
        cursor.execute("""
            INSERT INTO order_items (order_id, product_id, quantity)
            VALUES (%s, %s, %s)
        """, (new_order_id, pid, qty))

    conn.commit()
    cursor.close()
    conn.close()

    session.pop("cart", None)
    session['cart_count'] = 0

    return redirect(f"/user/order-summary/{new_order_id}")

from xhtml2pdf import pisa
from flask import make_response, send_file
import io

@app.route('/user/invoice/<int:order_id>')
def invoice_pdf(order_id):

    if 'user_id' not in session:
        return redirect('/user-login')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM orders WHERE order_id=%s", (order_id,))
    order = cursor.fetchone()

    cursor.execute("""
        SELECT oi.quantity, p.name, p.price 
        FROM order_items oi
        JOIN products p ON oi.product_id = p.product_id
        WHERE order_id=%s
    """, (order_id,))
    items = cursor.fetchall()

    cursor.close()
    conn.close()

    total = sum(item['quantity'] * item['price'] for item in items)

    # Load HTML template
    html = render_template('user/invoice_template.html',
                           order=order, items=items, total=total)

    # Create PDF in memory
    pdf_stream = io.BytesIO()
    pisa.CreatePDF(html, dest=pdf_stream)
    pdf_stream.seek(0)

    return send_file(pdf_stream,
                     download_name=f"invoice_{order_id}.pdf",
                     as_attachment=True,
                     mimetype='application/pdf')

# =====================================================
# MAIN
# =====================================================
if __name__ == "__main__":
    app.run(debug=True)
