from flask import Flask, render_template, request,redirect, url_for,session
from models import db, User, Trek, Booking
from datetime import date

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///trekking.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.secret_key = 'your_secret_key'  
db.init_app(app)

with app.app_context():
    db.create_all()


@app.route('/')
def home():
    return render_template('index.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        User_name = request.form.get('User_name')
        email = request.form.get('email')
        password = request.form.get('password')
        role = request.form.get('role')
        
        new_user = User(User_name=User_name, email=email, password=password, role=role)
        
        db.session.add(new_user)
        
        db.session.commit()
        
        print(f"--- DEBUG: Successfully saved {User_name} to the database! ---")
        
        return redirect(url_for('login'))
        
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        User_name = request.form.get('User_name')
        password = request.form.get('password')
        remember = request.form.get('remember') 
        
        user = User.query.filter_by(User_name=User_name).first()
        
        if user and user.password == password:
            print(f"--- DEBUG: {User_name} successfully passed the bouncer! ---")
            
            session['user_id'] = user.id
            session['role'] = user.role
            session['User_name'] = user.User_name

            if user.role == 'admin':
               return redirect(url_for('Dashboard_for_admin'))
            elif user.role == 'staff':
                return redirect(url_for('staff_dashboard'))
            else:
                return redirect(url_for('user_dashboard'))
            
        else:
            print(f"--- DEBUG: Login failed for {User_name}. ---")
            return "Invalid credentials. Please go back and try again."
            
    return render_template('login.html')


@app.route('/Dashboard_for_admin')
def Dashboard_for_admin():
    if 'User_name' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
    
    current_admin_name = session.get('User_name')
    
    user_count = User.query.filter_by(role='user').count()
    staff_count = User.query.filter_by(role='staff').count()
    
    
    trek_count = Trek.query.count()
    booking_count = Booking.query.count()
    
    return render_template(
        'Dashboard_for_admin.html', 
        admin_name=current_admin_name,
        total_users=user_count,
        total_staff=staff_count,
        total_treks=trek_count,       
        total_bookings=booking_count  
    )

@app.route('/staff_dashboard')
def staff_dashboard():
    if 'User_name' not in session or session.get('role') != 'staff':
        return redirect(url_for('login'))
    
    current_user_id = session.get('user_id')
    current_user_name = session.get('User_name')
    
    staff_member = User.query.get(current_user_id)
    
    if not staff_member.is_approved:
        return """
        <div style="text-align: center; margin-top: 50px; font-family: sans-serif;">
            <h2>Access Denied</h2>
            <p>Your account is currently pending Admin approval. Please check back later.</p>
            <a href="/" style="padding: 10px 20px; background: #000; color: #fff; text-decoration: none; border-radius: 5px;">Go to Home</a>
        </div>
        """
        
    assigned_treks = Trek.query.filter_by(staff_id=current_user_id).all()
    
    return render_template('staff_dashboard.html', user_name=current_user_name, treks=assigned_treks)

@app.route('/user_dashboard')
def user_dashboard():
    if 'User_name' not in session or session.get('role') != 'user':
        return redirect(url_for('login'))
        
    current_user_name = session.get('User_name')
    
    available_treks = Trek.query.filter_by(status='Open').all()
    
    return render_template(
        'user_dashboard.html', 
        user_name=current_user_name, 
        treks=available_treks
    )
@app.route('/add_trek', methods=['GET', 'POST'])
def add_trek():
    if 'User_name' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
        
    if request.method == 'POST':
        trek_name = request.form.get('name')
        location = request.form.get('location')
        difficulty = request.form.get('difficulty')
        duration = request.form.get('duration')
        available_slots = request.form.get('available_slots')
        
        new_trek = Trek(
            name=trek_name,
            location=location,
            difficulty=difficulty,
            duration=duration,
            available_slots=available_slots,
            status='Open' 
        )
        
        db.session.add(new_trek)
        db.session.commit()
        
        print(f"--- DEBUG: New trek '{trek_name}' successfully added! ---")
        
        return redirect(url_for('Dashboard_for_admin'))
        
    return render_template('add_trek.html')

@app.route('/manage_treks')
def manage_treks():
    if 'User_name' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    search_query = request.args.get('q')
    
    if search_query:
        if search_query.isdigit():
            all_treks = Trek.query.filter_by(id=int(search_query)).all()
        else:
            all_treks = Trek.query.filter(Trek.name.contains(search_query)).all()
    else:
        all_treks = Trek.query.all()
    
    trek_data = []
    for trek in all_treks:
        assigned_name = "Unassigned"
        if trek.staff_id:
            staff_member = User.query.get(trek.staff_id)
            if staff_member:
                assigned_name = staff_member.User_name

        trek_data.append({
            'id': trek.id,
            'name': trek.name,
            'location': trek.location,
            'difficulty': trek.difficulty,
            'duration': trek.duration,
            'available_slots': trek.available_slots,
            'status': trek.status,
            'staff_name': assigned_name
        })

    return render_template('manage_treks.html', treks=trek_data)

@app.route('/manage_staff')
def manage_staff():
    if 'User_name' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
        
    search_query = request.args.get('q')
    
    if search_query:
        if search_query.isdigit(): 
            all_users = User.query.filter(User.role != 'admin', User.id == int(search_query)).all()
        else: 
            all_users = User.query.filter(User.role != 'admin', User.User_name.contains(search_query)).all()
    else:
        all_users = User.query.filter(User.role != 'admin').all()
        
    return render_template('manage_staff.html', users=all_users)

@app.route('/approve_user/<int:user_id>')
def approve_user(user_id):
    if 'User_name' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
        
    user_to_update = User.query.get_or_404(user_id)
    
    user_to_update.is_approved = not user_to_update.is_approved
    
    db.session.commit()
    print(f"--- DEBUG: User {user_to_update.User_name} approval state updated to {user_to_update.is_approved} ---")
    
    return redirect(url_for('manage_staff'))


@app.route('/blacklist_user/<int:user_id>')
def blacklist_user(user_id):
    if 'User_name' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
        
    user_to_update = User.query.get_or_404(user_id)
    
    user_to_update.is_blacklisted = not user_to_update.is_blacklisted
    
    db.session.commit()
    print(f"--- DEBUG: User {user_to_update.User_name} blacklist state updated to {user_to_update.is_blacklisted} ---")
    
    return redirect(url_for('manage_staff'))

@app.route('/book_trek/<int:trek_id>')
def book_trek(trek_id):
    if 'User_name' not in session or session.get('role') != 'user':
        return redirect(url_for('login'))
        
    current_user_id = session.get('user_id')
    trek = Trek.query.get_or_404(trek_id)
    
    if trek.available_slots > 0:
        
        new_booking = Booking(
            user_id=current_user_id,
            trek_id=trek.id,
            booking_date=str(date.today()),
            status='Booked'
        )
        db.session.add(new_booking)
        
        trek.available_slots -= 1
        
        db.session.commit()
        print(f"--- DEBUG: User ID {current_user_id} successfully booked {trek.name}! ---")
        
    return redirect(url_for('user_dashboard'))

@app.route('/my_bookings')
def my_bookings():
    if 'User_name' not in session or session.get('role') != 'user':
        return redirect(url_for('login'))
        
    current_user_id = session.get('user_id')
    user_bookings = Booking.query.filter_by(user_id=current_user_id).all()
    
    my_trips = []
    for booking in user_bookings:
        trek = Trek.query.get(booking.trek_id)
        
        my_trips.append({
            'booking_id': booking.id,
            'trek_name': trek.name,
            'location': trek.location,
            'date': booking.booking_date,
            'status': booking.status
        })
        
    return render_template('my_bookings.html', trips=my_trips)

@app.route('/assign_staff/<int:trek_id>', methods=['GET', 'POST'])
def assign_staff(trek_id):
    if 'User_name' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
        
    trek_to_assign = Trek.query.get_or_404(trek_id)
    
    available_staff = User.query.filter_by(role='staff', is_approved=True).all()
    
    if request.method == 'POST':
        selected_staff_id = request.form.get('staff_id')
        
        trek_to_assign.staff_id = selected_staff_id
        db.session.commit()
        
        print(f"--- DEBUG: Assigned Staff ID {selected_staff_id} to Trek '{trek_to_assign.name}' ---")
        return redirect(url_for('manage_treks'))
        
    return render_template('assign_staff.html', trek=trek_to_assign, staff_members=available_staff)


@app.route('/manage_my_trek/<int:trek_id>', methods=['GET', 'POST'])
def manage_my_trek(trek_id):
    if 'User_name' not in session or session.get('role') != 'staff':
        return redirect(url_for('login'))
        
    current_user_id = session.get('user_id')
    trek = Trek.query.get_or_404(trek_id)
    
    if trek.staff_id != current_user_id:
        return "Unauthorized Access: You are not assigned to this trek.", 403

    if request.method == 'POST':
        trek.status = request.form.get('status')
        trek.available_slots = request.form.get('available_slots')
        db.session.commit()
        print(f"--- DEBUG: Staff updated Trek '{trek.name}' ---")
        return redirect(url_for('staff_dashboard'))
        
    trek_bookings = Booking.query.filter_by(trek_id=trek.id).all()
    
    registered_users = []
    for booking in trek_bookings:
        user = User.query.get(booking.user_id)
        registered_users.append({
            'booking_id': booking.id,
            'user_name': user.User_name,
            'email': user.email,
            'date': booking.booking_date
        })

    return render_template('manage_my_trek.html', trek=trek, booked_users=registered_users) 



@app.route('/edit_profile', methods=['GET', 'POST'])
def edit_profile():
    
    if 'User_name' not in session or session.get('role') != 'user':
        return redirect(url_for('login'))
        
    current_user_id = session.get('user_id')
    user_to_edit = User.query.get(current_user_id)
    
    if request.method == 'POST':
        new_username = request.form.get('User_name')
        new_email = request.form.get('email')
        
        user_to_edit.User_name = new_username
        user_to_edit.email = new_email
        db.session.commit()
        
        session['User_name'] = new_username
        
        print(f"--- DEBUG: User ID {current_user_id} updated their profile ---")
        return redirect(url_for('user_dashboard'))
        
    return render_template('edit_profile.html', user=user_to_edit)


if __name__ == '__main__':
    app.run(debug=True)