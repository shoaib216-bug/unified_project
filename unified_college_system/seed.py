# seed.py
from app import app
from models import db
from models.unified_models import User

def seed_database():
    with app.app_context():
        # Create all tables
        db.create_all()
        print("✅ Database tables created!")
        
        # Check if admin exists
        admin = User.query.filter_by(username='admin').first()
        
        if admin:
            print(f"⚠️ Admin user already exists: {admin.username}")
        else:
            # Create admin user
            admin = User(
                username='admin',
                email='admin@college.edu',
                role='admin',
                full_name='System Administrator'
            )
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
            print("✅ Admin user created!")
            print("   Username: admin")
            print("   Password: admin123")
        
        # Show all users
        print("\n📋 All users in database:")
        users = User.query.all()
        if users:
            for u in users:
                print(f"   - {u.username} ({u.role})")
        else:
            print("   No users found!")

if __name__ == '__main__':
    seed_database()