from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'user'
    
    id = db.Column(db.Integer, primary_key=True)
    User_name = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    
    is_approved = db.Column(db.Boolean, default=False)
    is_blacklisted = db.Column(db.Boolean, default=False)

class Trek(db.Model):
    __tablename__ = 'trek'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    location = db.Column(db.String(100), nullable=False)
    difficulty = db.Column(db.String(20), nullable=False) 
    duration = db.Column(db.Integer, nullable=False) 
    start_date = db.Column(db.String(20), nullable=True)
    available_slots = db.Column(db.Integer, nullable=False)
    
    status = db.Column(db.String(20), default='Pending') 
    
    staff_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    bookings = db.relationship('Booking', backref='trek', cascade='all, delete-orphan', lazy=True)
    reviews = db.relationship('Review', backref='trek', cascade='all, delete-orphan', lazy=True)

    def to_dict(self):
        avg_rating = None
        if self.reviews:
            avg_rating = round(sum(r.rating for r in self.reviews) / len(self.reviews), 2)
        return {
            'id': self.id,
            'name': self.name,
            'location': self.location,
            'difficulty': self.difficulty,
            'duration': self.duration,
            'start_date': self.start_date,
            'available_slots': self.available_slots,
            'status': self.status,
            'staff_id': self.staff_id,
            'average_rating': avg_rating,
            'review_count': len(self.reviews),
        }

class Booking(db.Model):
    __tablename__ = 'booking'
    
    id = db.Column(db.Integer, primary_key=True)
    
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    trek_id = db.Column(db.Integer, db.ForeignKey('trek.id'), nullable=False)
    
    booking_date = db.Column(db.String(50), nullable=False)
    status = db.Column(db.String(20), default='Booked')
    reviews = db.relationship('Review', backref='booking', cascade='all, delete-orphan', lazy=True)

class Review(db.Model):
    __tablename__ = 'review'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    trek_id = db.Column(db.Integer, db.ForeignKey('trek.id'), nullable=False)
    booking_id = db.Column(db.Integer, db.ForeignKey('booking.id'), nullable=False, unique=True)
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.String(50), nullable=False)

    user = db.relationship('User', backref='reviews', lazy=True)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'user_name': self.user.User_name if self.user else 'Unknown',
            'trek_id': self.trek_id,
            'booking_id': self.booking_id,
            'rating': self.rating,
            'comment': self.comment,
            'created_at': self.created_at,
        }