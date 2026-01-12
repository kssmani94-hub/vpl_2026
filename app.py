import os
import csv
from io import StringIO
from flask import Flask, render_template, request, redirect, url_for, flash, session, make_response
from flask_sqlalchemy import SQLAlchemy

app = Flask(__name__)

# --- Configuration ---
app.config['SECRET_KEY'] = 'Siva2026_VPL_Secure_Key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///vpl_database.db'
app.config['UPLOAD_FOLDER'] = 'static/uploads'

if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

db = SQLAlchemy(app)

# --- Database Model (All 17+ Fields) ---
class Player(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    vpl_id = db.Column(db.String(20), unique=True)
    full_name = db.Column(db.String(100), nullable=False)
    age = db.Column(db.Integer, nullable=False)
    phone = db.Column(db.String(15), unique=True, nullable=False)
    level = db.Column(db.String(50), nullable=False)
    ch_reg_same = db.Column(db.String(10))
    ch_mobile = db.Column(db.String(15), nullable=False)
    ch_name = db.Column(db.String(100), nullable=False)
    current_team = db.Column(db.String(100), nullable=False)
    prev_team = db.Column(db.String(100), nullable=True)
    role = db.Column(db.String(50), nullable=False)
    style = db.Column(db.String(100), nullable=True)
    photo = db.Column(db.String(200), nullable=False)
    shirt_name = db.Column(db.String(50), nullable=False)
    shirt_number = db.Column(db.Integer, nullable=False)
    shirt_size = db.Column(db.String(10), nullable=False)
    sleeves = db.Column(db.String(20), nullable=False)
    comments = db.Column(db.Text)
    status = db.Column(db.String(20), default='Pending Payment')
    payment_screenshot = db.Column(db.String(200), nullable=True)

with app.app_context():
    db.create_all()

# --- Routes ---

@app.route('/')
def home():
    total_slots = 150
    registered_count = Player.query.count()
    remaining = total_slots - registered_count
    # Note: No city names mentioned here, as requested
    return render_template('index.html', remaining=remaining, total_slots=total_slots)
    
@app.route('/register', methods=['GET', 'POST'])
def register():
    # 1. Check if the league is full (150 players)
    if Player.query.count() >= 150:
        flash('Registration is now full!', 'danger')
        return redirect(url_for('home'))

    if request.method == 'POST':
        phone = request.form.get('phone')
        
        # 2. Prevent duplicate phone registration
        if Player.query.filter_by(phone=phone).first():
            flash('This mobile number is already registered!', 'danger')
            return redirect(url_for('register'))
        
        # --- NEW GAP-FILLING LOGIC START ---
        # Get all existing VPL ID numbers currently in the database
        all_players = Player.query.all()
        existing_numbers = []
        for p in all_players:
            try:
                # Extracts the number from "VPL-005" -> 5
                num = int(p.vpl_id.split('-')[1])
                existing_numbers.append(num)
            except:
                continue
        
        # Find the smallest number starting from 1 that is NOT in the list
        new_id_num = 1
        while new_id_num in existing_numbers:
            new_id_num += 1
        
        # Format it back to VPL-001, VPL-002, etc.
        v_id = f"VPL-{new_id_num:03d}"
        # --- NEW GAP-FILLING LOGIC END ---
        
        # 3. Handle Photo Upload
        file = request.files.get('photo')
        if file:
            # Use the new v_id to name the file to keep it organized
            file_ext = file.filename.rsplit('.', 1)[1].lower()
            photo_fn = f"{v_id}.{file_ext}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], photo_fn))
        else:
            photo_fn = 'default.jpg'

        # 4. Save Player to Database
        new_p = Player(
            vpl_id=v_id, 
            full_name=request.form.get('full_name'), 
            age=request.form.get('age'),
            phone=phone, 
            level=request.form.get('level'), 
            ch_reg_same=request.form.get('ch_reg'),
            ch_mobile=request.form.get('ch_mobile'), 
            ch_name=request.form.get('ch_name'),
            current_team=request.form.get('current_team'), 
            prev_team=request.form.get('prev_team'),
            role=request.form.get('role'), 
            style=request.form.get('style'), 
            photo=photo_fn,
            shirt_name=request.form.get('shirt_name'), 
            shirt_number=request.form.get('shirt_number'),
            shirt_size=request.form.get('shirt_size'), 
            sleeves=request.form.get('sleeves'),
            comments=request.form.get('comments'),
            status='Awaiting Approval' # Ensure default status is set
        )
        
        db.session.add(new_p)
        db.session.commit()
        
        return redirect(url_for('payment', player_id=new_p.id))

    return render_template('register.html')
    
@app.route('/payment/<int:player_id>', methods=['GET', 'POST'])
def payment(player_id):
    player = Player.query.get_or_404(player_id)
    if request.method == 'POST':
        file = request.files.get('screenshot')
        if file:
            ext = file.filename.rsplit('.', 1)[1].lower()
            pay_name = f"PAY_{player.vpl_id}.{ext}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], pay_name))
            player.payment_screenshot = pay_name
            player.status = 'Awaiting Approval'
            db.session.commit()
            return render_template('payment.html', player=player, success=True)
    return render_template('payment.html', player=player, success=False)

@app.route('/check_status', methods=['GET', 'POST'])
def check_status():
    player = None
    if request.method == 'POST':
        player = Player.query.filter_by(phone=request.form.get('phone')).first()
        if not player: flash('No registration found.', 'danger')
    return render_template('status.html', player=player)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        if request.form.get('username') == 'admin' and request.form.get('password') == 'Siva2124':
            session['admin_logged_in'] = True
            return redirect(url_for('players'))
        flash('Invalid Credentials', 'danger')
    return render_template('login.html')

@app.route('/players')
def players():
    if not session.get('admin_logged_in'): return redirect(url_for('login'))
    return render_template('players.html', players=Player.query.all())

@app.route('/edit_player/<int:id>', methods=['GET', 'POST'])
def edit_player(id):
    if not session.get('admin_logged_in'): return redirect(url_for('login'))
    player = Player.query.get_or_404(id)
    if request.method == 'POST':
        try:
            player.full_name = request.form.get('full_name')
            player.phone = request.form.get('phone')
            player.age = request.form.get('age')
            player.current_team = request.form.get('current_team')
            player.level = request.form.get('level')
            player.role = request.form.get('role')
            player.status = request.form.get('status')
            player.shirt_name = request.form.get('shirt_name')
            player.shirt_number = request.form.get('shirt_number')
            player.shirt_size = request.form.get('shirt_size')
            player.sleeves = request.form.get('sleeves')
            player.ch_mobile = request.form.get('ch_mobile')
            player.ch_name = request.form.get('ch_name')
            db.session.commit()
            flash('Player Updated Successfully!', 'success')
            return redirect(url_for('players'))
        except Exception as e:
            db.session.rollback()
            return f"Error updating player: {str(e)}"
    return render_template('edit_player.html', player=player)

@app.route('/delete_player/<int:id>', methods=['POST'])
def delete_player(id):
    if not session.get('admin_logged_in'): return redirect(url_for('login'))
    player = Player.query.get_or_404(id)
    db.session.delete(player)
    db.session.commit()
    flash('Player Removed!', 'success')
    return redirect(url_for('players'))

@app.route('/export_players')
def export_players():
    if not session.get('admin_logged_in'): return redirect(url_for('login'))
    players_list = Player.query.all()
    si = StringIO()
    cw = csv.writer(si)
    # Full Header Row
    cw.writerow([
        'VPL ID', 'Full Name', 'Age', 'Phone', 'Level', 'CH Mobile', 
        'CH Name', 'Current Team', 'Previous Team', 'Role', 'Style', 
        'Shirt Name', 'Shirt No', 'Size', 'Sleeves', 'Status', 'Comments'
    ])
    for p in players_list:
        cw.writerow([
            p.vpl_id, p.full_name, p.age, p.phone, p.level, p.ch_mobile, 
            p.ch_name, p.current_team, p.prev_team, p.role, p.style, 
            p.shirt_name, p.shirt_number, p.shirt_size, p.sleeves, p.status, p.comments
        ])
    output = make_response(si.getvalue())
    output.headers["Content-Disposition"] = "attachment; filename=VPL_Full_Report_2026.csv"
    output.headers["Content-type"] = "text/csv"
    return output
    
@app.route('/logout')
def logout():
    session.pop('admin_logged_in', None)
    return redirect(url_for('home'))

if __name__ == '__main__':
    app.run(debug=True)