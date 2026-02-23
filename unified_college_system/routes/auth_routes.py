# routes/auth_routes.py
import os
import random
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app, session
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from models import User, College, db
from werkzeug.security import generate_password_hash

auth_bp = Blueprint('auth_bp', __name__)

# =========================================================
# === 1. UNIFIED LOGIN (Multi-College Support) ===
# =========================================================
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    # 1. If already logged in, go straight to dashboard
    if current_user.is_authenticated:
        return redirect(url_for('index'))
        
    if request.method == 'POST':
        c_name = request.form.get('college_name')
        username = request.form.get('username')
        password = request.form.get('password')

        # 2. Find the College
        college = College.query.filter_by(name=c_name).first()
        if not college:
            msg = f'Institution "{c_name}" not found.'
            flash(msg, 'danger')
            # Returning 401 allows login.js to show the error without a page refresh
            return render_template('auth/login.html'), 401

        # 3. Find the user inside that specific college
        user = User.query.filter_by(username=username, college_id=college.id).first()
        
        # 4. Validate Credentials
        if user and user.check_password(password):
            login_user(user)
            flash(f'Logged into {c_name} successfully!', 'success')
            # JS will follow this redirect automatically
            return redirect(url_for('index'))
        else:
            msg = 'Invalid username or password for this institution.'
            flash(msg, 'danger')
            return render_template('auth/login.html'), 401
            
    return render_template('auth/login.html')
# =========================================================
# === 2. ADMIN REGISTRATION (Creates New College) ===
# =========================================================
@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    # Security: Only allow registration via the secret developer key
    MY_SECRET_KEY = "SHOAIB216"
    provided_key = request.args.get('key')

    if provided_key != MY_SECRET_KEY:
        flash('Direct registration is restricted. Please use the activation link.', 'danger')
        return redirect(url_for('auth_bp.login'))

    if request.method == 'POST':
        c_name = request.form.get('college_name')
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        full_name = request.form.get('full_name')

        # 1. Check if College Name is already taken
        if College.query.filter_by(name=c_name).first():
            flash('This college is already registered in our system.', 'warning')
            return redirect(request.url)

        # 2. Check if Username is taken globally (simplest for now)
        if User.query.filter_by(username=username).first():
            flash('Username is already taken globally. Please choose another.', 'danger')
            return redirect(request.url)

        try:
            # A. Create the NEW College entry
            new_college = College(name=c_name)
            db.session.add(new_college)
            db.session.flush() # This generates the college.id immediately

            # B. Create the Master Admin for this specific college
            new_user = User(
                username=username, 
                email=email, 
                role='admin', 
                full_name=full_name,
                college_id=new_college.id # TAGGED to the new college
            )
            new_user.set_password(password)
            
            db.session.add(new_user)
            db.session.commit()
            
            flash(f'System setup for {c_name} complete! Log in as Admin.', 'success')
            return redirect(url_for('auth_bp.login'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Setup error: {str(e)}', 'danger')

    return render_template('auth/register.html')

# =========================================================
# === 3. PROFILE MANAGEMENT (Info + Photo Upload) ===
# =========================================================
@auth_bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        action = request.form.get('action')
        
        # --- Update Personal Info ---
        if action == 'update_info':
            current_user.full_name = request.form.get('full_name')
            current_user.contact_no = request.form.get('contact_no')
            db.session.commit()
            flash('Profile details updated successfully!', 'success')
            
        # --- Upload Profile Picture ---
        elif action == 'upload_photo':
            if 'profile_image' not in request.files:
                flash('No file selected', 'danger')
                return redirect(request.url)
            
            file = request.files['profile_image']
            if file and file.filename != '':
                # Delete old photo from disk if it exists
                if current_user.profile_image:
                    old_path = os.path.join(current_app.root_path, 'static', 'uploads', current_user.profile_image)
                    if os.path.exists(old_path):
                        os.remove(old_path)

                # Save new photo with unique name
                filename = secure_filename(f"user_{current_user.id}_{file.filename}")
                save_path = os.path.join(current_app.root_path, 'static', 'uploads', filename)
                
                # Ensure directory exists
                os.makedirs(os.path.dirname(save_path), exist_ok=True)
                
                file.save(save_path)
                current_user.profile_image = filename
                db.session.commit()
                flash('Profile picture updated!', 'success')
                
        return redirect(url_for('auth_bp.profile'))

    return render_template('auth/profile.html', user=current_user)

# =========================================================
# === 4. DELETE PROFILE PHOTO ===
# =========================================================
@auth_bp.route('/delete-photo', methods=['POST'])
@login_required
def delete_profile_photo():
    if current_user.profile_image:
        file_path = os.path.join(current_app.root_path, 'static', 'uploads', current_user.profile_image)
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            current_app.logger.error(f"Error deleting file: {e}")

        current_user.profile_image = None
        db.session.commit()
        flash('Profile picture removed.', 'info')
    
    return redirect(url_for('auth_bp.profile'))

# =========================================================
# === 5. PASSWORD MANAGEMENT & OTP STUBS ===
# =========================================================
@auth_bp.route('/change-password-request', methods=['POST'])
@login_required
def change_password_request():
    # Placeholder for SMS/OTP Logic from your original attendance project
    flash('OTP Sent to your registered mobile number.', 'info')
    return redirect(url_for('auth_bp.change_password_verify'))

@auth_bp.route('/change-password-verify', methods=['GET', 'POST'])
@login_required
def change_password_verify():
    if request.method == 'POST':
        new_pass = request.form.get('new_password')
        current_user.set_password(new_pass)
        db.session.commit()
        flash('Password changed successfully!', 'success')
        return redirect(url_for('auth_bp.profile'))
    return render_template('auth/verify_change_password.html')

@auth_bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        flash('Check your mobile for the password reset OTP.', 'info')
        return redirect(url_for('auth_bp.verify_otp'))
    return render_template('auth/forgot_password.html')

@auth_bp.route('/verify-otp', methods=['GET', 'POST'])
def verify_otp():
    if request.method == 'POST':
        return redirect(url_for('auth_bp.reset_password'))
    return render_template('auth/verify_otp.html')

@auth_bp.route('/reset-password', methods=['GET', 'POST'])
def reset_password():
    if request.method == 'POST':
        flash('Your password has been reset successfully.', 'success')
        return redirect(url_for('auth_bp.login'))
    return render_template('auth/reset_password.html')

# =========================================================
# === 6. LOGOUT ===
# =========================================================
@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('auth_bp.login'))