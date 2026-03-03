from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
import os
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash

# ================= CONFIG =================

UPLOAD_FOLDER = 'static/uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

# Secret Admin Configuration - CHANGE THESE VALUES TO YOUR OWN SECRET CREDENTIALS
SECRET_ADMIN_USERNAME = 'mayank902'  # Change this to a unique username only you know
SECRET_ADMIN_PASSWORD = '1717'   # Change this to a strong password only you know

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///tracelt.db'
app.secret_key = 'change_this_to_a_random_secret_key'
db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Ensure upload folder exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ================= MODELS =================

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)
    role = db.Column(db.String(20), default='user')  # user, seller, admin
    name = db.Column(db.String(100))
    class_name = db.Column(db.String(50))  # 'class' is keyword, so class_name
    age = db.Column(db.Integer)
    description = db.Column(db.Text)
    is_admin = db.Column(db.Boolean, default=False)

class Item(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    type = db.Column(db.String(20), nullable=False)  # Lost, Found, Sale
    category = db.Column(db.String(50), default='Other')  # Phone, ID Card, Book, Bag, Keys, Other
    image = db.Column(db.String(100))
    place = db.Column(db.String(100))
    date = db.Column(db.String(20))
    contact = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Float)
    condition = db.Column(db.String(20))
    status = db.Column(db.String(20), default='active')  # active, resolved, sold
    views = db.Column(db.Integer, default=0)
    meet_time = db.Column(db.String(50))
    meet_place = db.Column(db.String(100))
    seller_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)

# Create database if missing
with app.app_context():
    db.create_all()
    # Create secret admin user if it doesn't exist
    secret_admin = User.query.filter_by(username=SECRET_ADMIN_USERNAME).first()
    if not secret_admin:
        hashed_password = generate_password_hash(SECRET_ADMIN_PASSWORD, method='pbkdf2:sha256')
        secret_admin = User(
            username=SECRET_ADMIN_USERNAME,
            password=hashed_password,
            role='admin',
            is_admin=True,
            name='Secret Administrator',
            description='This is the secret admin account. Do not delete or modify.'
        )
        db.session.add(secret_admin)
        db.session.commit()
        print(f"Secret admin user '{SECRET_ADMIN_USERNAME}' created successfully.")

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ================= HELPERS =================

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ================= DECORATORS =================

def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or (current_user.role != 'admin' and not current_user.is_admin):
            flash('Access denied. Admin required.')
            return redirect(url_for('home'))
        return f(*args, **kwargs)
    return decorated_function

def seller_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role not in ['seller', 'admin']:
            flash('Access denied. Seller or Admin required.')
            return redirect(url_for('home'))
        return f(*args, **kwargs)
    return decorated_function

# ================= AUTH ROUTES =================

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            flash('Logged in successfully.')
            return redirect(url_for('home'))
        flash('Invalid username or password.')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        name = request.form.get('name')
        class_name = request.form.get('class')
        age_str = request.form.get('age')
        age = int(age_str) if age_str else None
        description = request.form.get('description')
        if User.query.filter_by(username=username).first():
            flash('Username already exists.')
            return redirect(url_for('register'))
        hashed_password = generate_password_hash(password, method='pbkdf2:sha256')
        new_user = User(username=username, password=hashed_password, name=name, class_name=class_name, age=age, description=description)
        db.session.add(new_user)
        db.session.commit()
        flash('Account created successfully.')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully.')
    return redirect(url_for('home'))

# ================= PROFILE ROUTE =================

@app.route('/profile')
@login_required
def profile():
    user = current_user
    items = Item.query.filter_by(seller_id=user.id).all()
    return render_template('profile.html', user=user, items=items)

@app.route('/dashboard')
@login_required
def dashboard():
    user = current_user
    items = Item.query.filter_by(seller_id=user.id).all()

    # Stats
    total_items = len(items)
    active_items = len([item for item in items if item.status == 'active'])
    resolved_items = len([item for item in items if item.status == 'resolved'])
    sold_items = len([item for item in items if item.status == 'sold'])
    total_views = sum(item.views for item in items)

    return render_template('dashboard.html', user=user, items=items,
                         total_items=total_items, active_items=active_items,
                         resolved_items=resolved_items, sold_items=sold_items,
                         total_views=total_views)

@app.route('/mark_resolved/<int:id>', methods=['POST'])
@login_required
def mark_resolved(id):
    item = Item.query.get_or_404(id)
    if item.seller_id != current_user.id:
        flash('Access denied.')
        return redirect(url_for('dashboard'))
    item.status = 'resolved'
    db.session.commit()
    flash('Item marked as resolved.')
    return redirect(url_for('dashboard'))

@app.route('/mark_sold/<int:id>', methods=['POST'])
@login_required
def mark_sold(id):
    item = Item.query.get_or_404(id)
    if item.seller_id != current_user.id:
        flash('Access denied.')
        return redirect(url_for('dashboard'))
    item.status = 'sold'
    db.session.commit()
    flash('Item marked as sold.')
    return redirect(url_for('dashboard'))

@app.route('/delete_item/<int:id>', methods=['POST'])
@login_required
def delete_item(id):
    item = Item.query.get_or_404(id)
    if item.seller_id != current_user.id:
        flash('Access denied.')
        return redirect(url_for('dashboard'))
    db.session.delete(item)
    db.session.commit()
    flash('Item deleted successfully.')
    return redirect(url_for('dashboard'))

# ================= ROUTES =================

@app.route('/')
def home():
    category = request.args.get('category', '')
    type_filter = request.args.get('type', '')

    items_query = Item.query.filter(Item.status == 'active')
    if category:
        items_query = items_query.filter_by(category=category)
    if type_filter:
        items_query = items_query.filter_by(type=type_filter)

    items = items_query.order_by(Item.id.desc()).all()
    return render_template('index.html', items=items)

@app.route('/add', methods=['GET', 'POST'])
@login_required
def add_item():
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        type = request.form.get('type')
        category = request.form.get('category', 'Other')
        place = request.form.get('place')
        date = request.form.get('date')
        contact = request.form.get('contact')
        price_str = request.form.get('price')
        price = float(price_str) if price_str else None
        condition = request.form.get('condition')
        meet_time = request.form.get('meet_time')
        meet_place = request.form.get('meet_place')

        # Image upload
        image = None
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                image = filename

        new_item = Item(
            title=title,
            description=description,
            type=type,
            category=category,
            place=place,
            date=date,
            contact=contact,
            price=price,
            condition=condition,
            meet_time=meet_time,
            meet_place=meet_place,
            image=image,
            seller_id=current_user.id
        )
        db.session.add(new_item)
        db.session.commit()
        flash('Item added successfully!')
        return redirect(url_for('home'))
    return render_template('add.html')

@app.route('/item/<int:id>')
def item_details(id):
    item = Item.query.get_or_404(id)
    item.views += 1
    db.session.commit()
    return render_template('details.html', item=item)

@app.route('/update_status/<int:id>', methods=['POST'])
def update_status(id):
    item = Item.query.get_or_404(id)
    item.status = request.form.get('status')
    db.session.commit()
    flash('Status updated!')
    return redirect(url_for('item_details', id=id))

@app.route('/search')
def search():
    query = request.args.get('q', '')
    type_filter = request.args.get('type', '')
    category = request.args.get('category', '')
    status_filter = request.args.get('status', '')

    items_query = Item.query.filter(Item.status == 'active')
    if query:
        items_query = items_query.filter(
            (Item.title.contains(query)) | (Item.description.contains(query))
        )
    if type_filter:
        items_query = items_query.filter_by(type=type_filter)
    if category:
        items_query = items_query.filter_by(category=category)
    if status_filter:
        items_query = items_query.filter_by(status=status_filter)

    items = items_query.order_by(Item.id.desc()).all()
    return render_template('search.html', items=items, query=query, type=type_filter, category=category, status=status_filter)

@app.route('/about')
def about():
    return render_template('about.html')

# ================= SELLER ROUTES =================

@app.route('/seller')
@seller_required
def seller_dashboard():
    items = Item.query.filter_by(seller_id=current_user.id).all()

    # Stats
    total_items = len(items)
    active_items = len([item for item in items if item.status == 'active'])
    sold_items = len([item for item in items if item.status == 'sold'])
    total_views = sum(item.views for item in items)

    return render_template('seller_panel.html', items=items,
                         total_items=total_items, active_items=active_items,
                         sold_items=sold_items, total_views=total_views)

@app.route('/seller/add', methods=['GET', 'POST'])
@seller_required
def seller_add():
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        type = request.form.get('type')
        place = request.form.get('place')
        date = request.form.get('date')
        contact = request.form.get('contact')
        price_str = request.form.get('price')
        price = float(price_str) if price_str else None
        condition = request.form.get('condition')
        meet_time = request.form.get('meet_time')
        meet_place = request.form.get('meet_place')

        image = None
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                image = filename

        new_item = Item(
            title=title,
            description=description,
            type=type,
            place=place,
            date=date,
            contact=contact,
            price=price,
            condition=condition,
            meet_time=meet_time,
            meet_place=meet_place,
            image=image,
            seller_id=current_user.id
        )
        db.session.add(new_item)
        db.session.commit()
        flash('Item added successfully!')
        return redirect(url_for('seller_dashboard'))
    return render_template('seller/add.html')

@app.route('/seller/my-items')
@seller_required
def seller_my_items():
    items = Item.query.filter_by(seller_id=current_user.id).all()
    return render_template('seller/my_items.html', items=items)

@app.route('/seller/edit/<int:id>', methods=['GET', 'POST'])
@seller_required
def seller_edit(id):
    item = Item.query.get_or_404(id)
    if item.seller_id != current_user.id:
        flash('Access denied.')
        return redirect(url_for('seller_dashboard'))
    if request.method == 'POST':
        item.title = request.form.get('title')
        item.description = request.form.get('description')
        item.type = request.form.get('type')
        item.place = request.form.get('place')
        item.date = request.form.get('date')
        item.contact = request.form.get('contact')
        price_str = request.form.get('price')
        item.price = float(price_str) if price_str else None
        item.condition = request.form.get('condition')
        item.meet_time = request.form.get('meet_time')
        item.meet_place = request.form.get('meet_place')
        item.status = request.form.get('status')

        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                item.image = filename

        db.session.commit()
        flash('Item updated successfully!')
        return redirect(url_for('seller_my_items'))
    return render_template('seller/edit.html', item=item)

@app.route('/seller/delete/<int:id>', methods=['POST'])
@seller_required
def seller_delete(id):
    item = Item.query.get_or_404(id)
    if item.seller_id != current_user.id:
        flash('Access denied.')
        return redirect(url_for('seller_dashboard'))
    db.session.delete(item)
    db.session.commit()
    flash('Item deleted successfully!')
    return redirect(url_for('seller_my_items'))

# ================= ADMIN ROUTES =================

@app.route('/admin')
@admin_required
def admin_dashboard():
    users = User.query.all()
    items = Item.query.all()

    # Stats
    total_users = len(users)
    total_items = len(items)
    active_items = len([item for item in items if item.status == 'active'])
    resolved_items = len([item for item in items if item.status == 'resolved'])

    return render_template('admin_panel.html', users=users, items=items,
                         total_users=total_users, total_items=total_items,
                         active_items=active_items, resolved_items=resolved_items)

@app.route('/admin/users')
@admin_required
def admin_users():
    users = User.query.all()
    return render_template('admin/users.html', users=users, secret_admin_username=SECRET_ADMIN_USERNAME)

@app.route('/admin/change_role/<int:id>', methods=['POST'])
@admin_required
def admin_change_role(id):
    user = User.query.get_or_404(id)
    # Prevent changing the role of the secret admin
    if user.username == SECRET_ADMIN_USERNAME:
        flash('Cannot change the role of the secret administrator.')
        return redirect(url_for('admin_dashboard'))
    new_role = request.form.get('role')
    if new_role in ['user', 'seller', 'admin']:
        user.role = new_role
        if new_role == 'admin':
            user.is_admin = True
        else:
            user.is_admin = False
        db.session.commit()
        flash(f'Role changed to {new_role}.')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/toggle_admin/<int:id>', methods=['POST'])
@admin_required
def admin_toggle_admin(id):
    user = User.query.get_or_404(id)
    if user.username == SECRET_ADMIN_USERNAME:
        flash('Cannot modify the secret administrator.')
        return redirect(url_for('admin_dashboard'))
    user.is_admin = not user.is_admin
    db.session.commit()
    status = 'granted' if user.is_admin else 'revoked'
    flash(f'Admin privileges {status} for {user.username}.')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/delete_user/<int:id>', methods=['POST'])
@admin_required
def admin_delete_user(id):
    user = User.query.get_or_404(id)
    # Prevent deleting the secret admin
    if user.username == SECRET_ADMIN_USERNAME:
        flash('Cannot delete the secret administrator.')
        return redirect(url_for('admin_dashboard'))
    if user.id == current_user.id:
        flash('Cannot delete yourself.')
        return redirect(url_for('admin_dashboard'))
    # Also delete user's items
    Item.query.filter_by(seller_id=user.id).delete()
    db.session.delete(user)
    db.session.commit()
    flash('User and their items deleted.')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/delete_item/<int:id>', methods=['POST'])
@admin_required
def admin_delete_item(id):
    item = Item.query.get_or_404(id)
    db.session.delete(item)
    db.session.commit()
    flash('Item deleted.')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/change_item_status/<int:id>', methods=['POST'])
@admin_required
def admin_change_item_status(id):
    item = Item.query.get_or_404(id)
    new_status = request.form.get('status')
    if new_status in ['active', 'resolved', 'sold']:
        item.status = new_status
        db.session.commit()
        flash(f'Item status changed to {new_status}.')
    return redirect(url_for('admin_dashboard'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=False)
