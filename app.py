import os
from datetime import date

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass
from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for
from sqlalchemy import func, inspect, text
from werkzeug.security import check_password_hash, generate_password_hash

from models import Booking, Review, Trek, User, db
from tinyfish_service import research_trek_costs

app = Flask(__name__)

database_url = os.environ.get('DATABASE_URL', 'sqlite:///trekking.db')
if database_url.startswith('mysql://'):
    database_url = database_url.replace('mysql://', 'mysql+pymysql://', 1)

app.config['SQLALCHEMY_DATABASE_URI'] = database_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')

db.init_app(app)


def ensure_schema():
    """Create tables and safely add new columns to existing databases."""
    db.create_all()
    inspector = inspect(db.engine)
    if 'trek' in inspector.get_table_names():
        columns = [col['name'] for col in inspector.get_columns('trek')]
        if 'start_date' not in columns:
            db.session.execute(text('ALTER TABLE trek ADD COLUMN start_date VARCHAR(20)'))
            db.session.commit()


with app.app_context():
    ensure_schema()


@app.route('/')
def home():
    return render_template('index.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        User_name = (request.form.get('User_name') or '').strip()
        email = (request.form.get('email') or '').strip()
        password = request.form.get('password') or ''
        role = (request.form.get('role') or '').strip().lower()

        if role not in ('user', 'staff'):
            flash('Invalid role selected. Only User or Staff registration is allowed.', 'danger')
            return redirect(url_for('register'))

        if not User_name or not email or not password:
            flash('All fields are required.', 'danger')
            return redirect(url_for('register'))

        if User.query.filter((User.User_name == User_name) | (User.email == email)).first():
            flash('Username or email already exists.', 'warning')
            return redirect(url_for('register'))

        new_user = User(
            User_name=User_name,
            email=email,
            password=generate_password_hash(password),
            role=role,
            is_approved=(role == 'user'),
        )
        db.session.add(new_user)
        db.session.commit()

        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        User_name = (request.form.get('User_name') or '').strip()
        password = request.form.get('password') or ''

        user = User.query.filter_by(User_name=User_name).first()

        if user and check_password_hash(user.password, password):
            if user.is_blacklisted:
                flash('Your account has been blacklisted. Please contact an administrator.', 'danger')
                return render_template('login.html'), 403

            session['user_id'] = user.id
            session['role'] = user.role
            session['User_name'] = user.User_name

            if user.role == 'admin':
                return redirect(url_for('Dashboard_for_admin'))
            if user.role == 'staff':
                return redirect(url_for('staff_dashboard'))
            return redirect(url_for('user_dashboard'))

        flash('Invalid username or password.', 'danger')
        return render_template('login.html'), 401

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('home'))


@app.route('/Dashboard_for_admin')
def Dashboard_for_admin():
    if 'User_name' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    current_admin_name = session.get('User_name')
    user_count = User.query.filter_by(role='user').count()
    staff_count = User.query.filter_by(role='staff').count()
    trek_count = Trek.query.count()
    booking_count = Booking.query.filter(Booking.status != 'Cancelled').count()

    treks = Trek.query.all()
    trek_labels = []
    trek_booking_counts = []
    for t in treks:
        active_count = Booking.query.filter(
            Booking.trek_id == t.id, Booking.status != 'Cancelled'
        ).count()
        trek_labels.append(t.name)
        trek_booking_counts.append(active_count)

    diff_rows = (
        db.session.query(Trek.difficulty, func.count(Trek.id))
        .group_by(Trek.difficulty)
        .all()
    )
    diff_labels = [row[0] for row in diff_rows]
    diff_counts = [row[1] for row in diff_rows]

    return render_template(
        'Dashboard_for_admin.html',
        admin_name=current_admin_name,
        total_users=user_count,
        total_staff=staff_count,
        total_treks=trek_count,
        total_bookings=booking_count,
        trek_labels=trek_labels,
        trek_booking_counts=trek_booking_counts,
        diff_labels=diff_labels,
        diff_counts=diff_counts,
    )


@app.route('/staff_dashboard')
def staff_dashboard():
    if 'User_name' not in session or session.get('role') != 'staff':
        return redirect(url_for('login'))

    current_user_id = session.get('user_id')
    current_user_name = session.get('User_name')
    staff_member = db.session.get(User, current_user_id)

    if not staff_member or staff_member.is_blacklisted:
        session.clear()
        flash('Your account is not accessible.', 'danger')
        return redirect(url_for('login'))

    if not staff_member.is_approved:
        return """
        <div style="text-align: center; margin-top: 50px; font-family: sans-serif;">
            <h2>Access Denied</h2>
            <p>Your account is currently pending Admin approval. Please check back later.</p>
            <a href="/logout" style="padding: 10px 20px; background: #000; color: #fff; text-decoration: none; border-radius: 5px;">Logout</a>
        </div>
        """

    assigned_treks = Trek.query.filter_by(staff_id=current_user_id).all()
    return render_template('staff_dashboard.html', user_name=current_user_name, treks=assigned_treks)


@app.route('/user_dashboard')
def user_dashboard():
    if 'User_name' not in session or session.get('role') != 'user':
        return redirect(url_for('login'))

    current_user_id = session.get('user_id')
    user = db.session.get(User, current_user_id)
    if not user or user.is_blacklisted:
        session.clear()
        flash('Your account has been blacklisted.', 'danger')
        return redirect(url_for('login'))

    search_q = (request.args.get('q') or '').strip()
    difficulty_filter = (request.args.get('difficulty') or '').strip()
    location_filter = (request.args.get('location') or '').strip()

    query = Trek.query.filter_by(status='Open')
    if search_q:
        query = query.filter(
            Trek.name.ilike(f'%{search_q}%') | Trek.location.ilike(f'%{search_q}%')
        )
    if difficulty_filter:
        query = query.filter_by(difficulty=difficulty_filter)
    if location_filter:
        query = query.filter(Trek.location.ilike(f'%{location_filter}%'))

    available_treks = query.all()
    distinct_locations = sorted(
        {row[0] for row in db.session.query(Trek.location).filter_by(status='Open').all()}
    )

    trek_cards = []
    for trek in available_treks:
        reviews = Review.query.filter_by(trek_id=trek.id).order_by(Review.id.desc()).all()
        avg_rating = (
            round(sum(r.rating for r in reviews) / len(reviews), 1) if reviews else None
        )
        trek_cards.append({
            'trek': trek,
            'avg_rating': avg_rating,
            'review_count': len(reviews),
            'reviews': reviews[:3],
        })

    return render_template(
        'user_dashboard.html',
        user_name=session.get('User_name'),
        trek_cards=trek_cards,
        locations=distinct_locations,
        q=search_q,
        difficulty=difficulty_filter,
        location=location_filter,
    )


@app.route('/add_trek', methods=['GET', 'POST'])
def add_trek():
    if 'User_name' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    if request.method == 'POST':
        trek_name = request.form.get('name')
        location = request.form.get('location')
        difficulty = request.form.get('difficulty')
        duration = int(request.form.get('duration'))
        start_date = request.form.get('start_date') or None
        available_slots = int(request.form.get('available_slots'))

        new_trek = Trek(
            name=trek_name,
            location=location,
            difficulty=difficulty,
            duration=duration,
            start_date=start_date,
            available_slots=available_slots,
            status='Open',
        )
        db.session.add(new_trek)
        db.session.commit()
        flash(f"Trek '{trek_name}' added successfully.", 'success')
        return redirect(url_for('manage_treks'))

    return render_template('add_trek.html')


@app.route('/edit_trek/<int:trek_id>', methods=['GET', 'POST'])
def edit_trek(trek_id):
    if 'User_name' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    trek = Trek.query.get_or_404(trek_id)

    if request.method == 'POST':
        trek.name = request.form.get('name')
        trek.location = request.form.get('location')
        trek.difficulty = request.form.get('difficulty')
        trek.duration = int(request.form.get('duration'))
        trek.start_date = request.form.get('start_date') or None
        trek.available_slots = int(request.form.get('available_slots'))
        trek.status = request.form.get('status') or trek.status
        db.session.commit()
        flash(f"Trek '{trek.name}' updated successfully.", 'success')
        return redirect(url_for('manage_treks'))

    return render_template('edit_trek.html', trek=trek)


@app.route('/delete_trek/<int:trek_id>', methods=['POST'])
def delete_trek(trek_id):
    if 'User_name' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    trek = Trek.query.get_or_404(trek_id)
    name = trek.name
    db.session.delete(trek)
    db.session.commit()
    flash(f"Trek '{name}' deleted.", 'info')
    return redirect(url_for('manage_treks'))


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
        assigned_name = 'Unassigned'
        if trek.staff_id:
            staff_member = db.session.get(User, trek.staff_id)
            if staff_member:
                assigned_name = staff_member.User_name

        trek_data.append({
            'id': trek.id,
            'name': trek.name,
            'location': trek.location,
            'difficulty': trek.difficulty,
            'duration': trek.duration,
            'start_date': trek.start_date or 'TBD',
            'available_slots': trek.available_slots,
            'status': trek.status,
            'staff_name': assigned_name,
        })

    return render_template('manage_treks.html', treks=trek_data)


@app.route('/manage_staff')
def manage_staff():
    if 'User_name' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    search_query = request.args.get('q')

    if search_query:
        if search_query.isdigit():
            all_users = User.query.filter(
                User.role != 'admin', User.id == int(search_query)
            ).all()
        else:
            all_users = User.query.filter(
                User.role != 'admin', User.User_name.contains(search_query)
            ).all()
    else:
        all_users = User.query.filter(User.role != 'admin').all()

    return render_template('manage_staff.html', users=all_users)


@app.route('/approve_user/<int:user_id>', methods=['POST'])
def approve_user(user_id):
    if 'User_name' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    user_to_update = User.query.get_or_404(user_id)
    user_to_update.is_approved = not user_to_update.is_approved
    db.session.commit()
    flash(
        f"Updated approval status for {user_to_update.User_name}.",
        'success',
    )
    return redirect(url_for('manage_staff'))


@app.route('/blacklist_user/<int:user_id>', methods=['POST'])
def blacklist_user(user_id):
    if 'User_name' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    user_to_update = User.query.get_or_404(user_id)
    user_to_update.is_blacklisted = not user_to_update.is_blacklisted
    db.session.commit()
    flash(
        f"Updated blacklist status for {user_to_update.User_name}.",
        'warning',
    )
    return redirect(url_for('manage_staff'))


@app.route('/book_trek/<int:trek_id>', methods=['POST'])
def book_trek(trek_id):
    if 'User_name' not in session or session.get('role') != 'user':
        return redirect(url_for('login'))

    current_user_id = session.get('user_id')
    user = db.session.get(User, current_user_id)
    if not user or user.is_blacklisted:
        session.clear()
        flash('Blacklisted users cannot book treks.', 'danger')
        return redirect(url_for('login'))

    trek = Trek.query.get_or_404(trek_id)

    if trek.status != 'Open':
        flash('This trek is not open for booking.', 'warning')
        return redirect(url_for('user_dashboard'))

    if trek.available_slots > 0:
        new_booking = Booking(
            user_id=current_user_id,
            trek_id=trek.id,
            booking_date=str(date.today()),
            status='Booked',
        )
        db.session.add(new_booking)
        trek.available_slots -= 1
        db.session.commit()
        flash(f"Successfully booked '{trek.name}'!", 'success')
    else:
        flash('No slots available for this trek.', 'danger')

    return redirect(url_for('user_dashboard'))


@app.route('/cancel_booking/<int:booking_id>', methods=['POST'])
def cancel_booking(booking_id):
    if 'User_name' not in session or session.get('role') != 'user':
        return redirect(url_for('login'))

    current_user_id = session.get('user_id')
    booking = Booking.query.get_or_404(booking_id)

    if booking.user_id != current_user_id:
        return 'Unauthorized Access', 403

    trek = db.session.get(Trek, booking.trek_id)
    if booking.status == 'Booked':
        booking.status = 'Cancelled'
        if trek:
            trek.available_slots += 1
        db.session.commit()
        flash('Booking cancelled and slot restored.', 'info')
    else:
        flash('This booking cannot be cancelled.', 'warning')

    return redirect(url_for('my_bookings'))


@app.route('/my_bookings')
def my_bookings():
    if 'User_name' not in session or session.get('role') != 'user':
        return redirect(url_for('login'))

    current_user_id = session.get('user_id')
    user_bookings = (
        Booking.query.filter_by(user_id=current_user_id)
        .order_by(Booking.id.desc())
        .all()
    )

    my_trips = []
    for booking in user_bookings:
        trek = db.session.get(Trek, booking.trek_id)
        existing_review = Review.query.filter_by(booking_id=booking.id).first()
        my_trips.append({
            'booking_id': booking.id,
            'trek_id': trek.id if trek else None,
            'trek_name': trek.name if trek else 'Removed Trek',
            'location': trek.location if trek else '-',
            'start_date': (trek.start_date or 'TBD') if trek else '-',
            'trek_status': trek.status if trek else '-',
            'date': booking.booking_date,
            'status': booking.status,
            'can_cancel': booking.status == 'Booked' and (trek and trek.status != 'Completed'),
            'can_review': (
                booking.status == 'Booked'
                and trek is not None
                and trek.status == 'Completed'
                and existing_review is None
            ),
            'review': existing_review,
        })

    return render_template('my_bookings.html', trips=my_trips)


@app.route('/review_trek/<int:booking_id>', methods=['POST'])
def review_trek(booking_id):
    if 'User_name' not in session or session.get('role') != 'user':
        return redirect(url_for('login'))

    current_user_id = session.get('user_id')
    booking = Booking.query.get_or_404(booking_id)

    if booking.user_id != current_user_id:
        return 'Unauthorized Access', 403

    trek = db.session.get(Trek, booking.trek_id)
    if not trek or trek.status != 'Completed' or booking.status != 'Booked':
        flash('You can only review completed treks that you attended.', 'warning')
        return redirect(url_for('my_bookings'))

    if Review.query.filter_by(booking_id=booking.id).first():
        flash('You have already reviewed this booking.', 'info')
        return redirect(url_for('my_bookings'))

    try:
        rating = int(request.form.get('rating', 0))
    except ValueError:
        rating = 0
    comment = (request.form.get('comment') or '').strip()

    if rating < 1 or rating > 5:
        flash('Rating must be between 1 and 5.', 'danger')
        return redirect(url_for('my_bookings'))

    new_review = Review(
        user_id=current_user_id,
        trek_id=trek.id,
        booking_id=booking.id,
        rating=rating,
        comment=comment,
        created_at=str(date.today()),
    )
    db.session.add(new_review)
    db.session.commit()
    flash('Thank you for your review!', 'success')
    return redirect(url_for('my_bookings'))


@app.route('/assign_staff/<int:trek_id>', methods=['GET', 'POST'])
def assign_staff(trek_id):
    if 'User_name' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    trek_to_assign = Trek.query.get_or_404(trek_id)
    available_staff = User.query.filter_by(
        role='staff', is_approved=True, is_blacklisted=False
    ).all()

    if request.method == 'POST':
        selected_staff_id = request.form.get('staff_id')
        trek_to_assign.staff_id = int(selected_staff_id)
        db.session.commit()
        flash(f"Assigned staff to '{trek_to_assign.name}'.", 'success')
        return redirect(url_for('manage_treks'))

    return render_template(
        'assign_staff.html', trek=trek_to_assign, staff_members=available_staff
    )


@app.route('/manage_my_trek/<int:trek_id>', methods=['GET', 'POST'])
def manage_my_trek(trek_id):
    if 'User_name' not in session or session.get('role') != 'staff':
        return redirect(url_for('login'))

    current_user_id = session.get('user_id')
    trek = Trek.query.get_or_404(trek_id)

    if trek.staff_id != current_user_id:
        return 'Unauthorized Access: You are not assigned to this trek.', 403

    if request.method == 'POST':
        trek.status = request.form.get('status')
        trek.available_slots = int(request.form.get('available_slots'))
        db.session.commit()
        flash(f"Updated trek '{trek.name}'.", 'success')
        return redirect(url_for('staff_dashboard'))

    trek_bookings = Booking.query.filter_by(trek_id=trek.id).all()
    registered_users = []
    for booking in trek_bookings:
        user = db.session.get(User, booking.user_id)
        registered_users.append({
            'booking_id': booking.id,
            'user_name': user.User_name if user else 'Unknown',
            'email': user.email if user else '-',
            'date': booking.booking_date,
            'status': booking.status,
        })

    return render_template(
        'manage_my_trek.html', trek=trek, booked_users=registered_users
    )


@app.route('/edit_profile', methods=['GET', 'POST'])
def edit_profile():
    if 'User_name' not in session or session.get('role') != 'user':
        return redirect(url_for('login'))

    current_user_id = session.get('user_id')
    user_to_edit = db.session.get(User, current_user_id)

    if request.method == 'POST':
        new_username = request.form.get('User_name')
        new_email = request.form.get('email')

        user_to_edit.User_name = new_username
        user_to_edit.email = new_email
        db.session.commit()

        session['User_name'] = new_username
        flash('Profile updated successfully.', 'success')
        return redirect(url_for('user_dashboard'))

    return render_template('edit_profile.html', user=user_to_edit)


# --- REST API Endpoints ---

@app.route('/treks_api', methods=['GET'])
def treks_api_explorer():
    if 'User_name' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    q = (request.args.get('q') or '').strip()
    difficulty = (request.args.get('difficulty') or '').strip()
    location = (request.args.get('location') or '').strip()
    status = (request.args.get('status') or '').strip()

    query = Trek.query
    if q:
        query = query.filter(Trek.name.ilike(f'%{q}%') | Trek.location.ilike(f'%{q}%'))
    if difficulty:
        query = query.filter_by(difficulty=difficulty)
    if location:
        query = query.filter(Trek.location.ilike(f'%{location}%'))
    if status:
        query = query.filter_by(status=status)

    treks = [t.to_dict() for t in query.all()]
    payload = {'count': len(treks), 'treks': treks}

    params = []
    if q:
        params.append(f'q={q}')
    if difficulty:
        params.append(f'difficulty={difficulty}')
    if location:
        params.append(f'location={location}')
    if status:
        params.append(f'status={status}')
    api_url = '/api/treks' + (('?' + '&'.join(params)) if params else '')

    return render_template(
        'api_explorer.html',
        payload=payload,
        api_url=api_url,
        q=q,
        difficulty=difficulty,
        location=location,
        status=status,
    )


@app.route('/api/treks', methods=['GET'])
def api_get_treks():
    query = Trek.query
    q = (request.args.get('q') or '').strip()
    difficulty = (request.args.get('difficulty') or '').strip()
    location = (request.args.get('location') or '').strip()
    status = (request.args.get('status') or '').strip()

    if q:
        query = query.filter(Trek.name.ilike(f'%{q}%') | Trek.location.ilike(f'%{q}%'))
    if difficulty:
        query = query.filter_by(difficulty=difficulty)
    if location:
        query = query.filter(Trek.location.ilike(f'%{location}%'))
    if status:
        query = query.filter_by(status=status)

    treks = [t.to_dict() for t in query.all()]
    return jsonify({'count': len(treks), 'treks': treks})


@app.route('/api/treks/<int:trek_id>', methods=['GET'])
def api_get_trek_detail(trek_id):
    trek = db.session.get(Trek, trek_id)
    if not trek:
        return jsonify({'error': 'Trek not found'}), 404

    reviews = [r.to_dict() for r in Review.query.filter_by(trek_id=trek.id).all()]
    return jsonify({'trek': trek.to_dict(), 'reviews': reviews})


@app.route('/api/treks/<int:trek_id>/cost-research', methods=['POST'])
def api_trek_cost_research(trek_id):
    if 'User_name' not in session:
        return jsonify({'error': 'Authentication required'}), 401

    trek = db.session.get(Trek, trek_id)
    if not trek:
        return jsonify({'error': 'Trek not found'}), 404

    result = research_trek_costs(
        trek_name=trek.name,
        location=trek.location,
        duration=trek.duration,
        difficulty=trek.difficulty,
    )
    return jsonify(result)


if __name__ == '__main__':
    debug_mode = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'
    port = int(os.environ.get('PORT', 5000))
    app.run(debug=debug_mode, host='0.0.0.0', port=port)
