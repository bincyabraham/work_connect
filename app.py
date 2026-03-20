from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import mysql.connector
import os
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'workconnect_secret_key_2024'
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# ─── MySQL Connection ──────────────────────────────────────────────────────────
def get_db():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="root1234",
        database="workconnect"
    )

# ─── Helpers ──────────────────────────────────────────────────────────────────
def current_user():
    uid = session.get('user_id')
    if not uid:
        return None
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users WHERE id = %s", (uid,))
    user = cursor.fetchone()
    cursor.close()
    db.close()
    return user

def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please login first.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

def role_required(*roles):
    from functools import wraps
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            user = current_user()
            if not user or user.get('role') not in roles:
                flash('Access denied.', 'danger')
                return redirect(url_for('index'))
            return f(*args, **kwargs)
        return decorated
    return decorator

# ─── Routes ───────────────────────────────────────────────────────────────────
@app.route('/')
def index():
    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute("SELECT COUNT(*) as total FROM jobs")
    total_jobs = cursor.fetchone()['total']

    cursor.execute("SELECT COUNT(*) as total FROM services")
    total_services = cursor.fetchone()['total']

    cursor.execute("SELECT COUNT(*) as total FROM users")
    total_users = cursor.fetchone()['total']

    cursor.close()
    db.close()

    return render_template('index.html',
                           user=current_user(),
                           total_jobs=total_jobs,
                           total_services=total_services,
                           total_users=total_users)

# ─── Register ─────────────────────────────────────────────────────────────────
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email    = request.form['email'].strip().lower()
        password = request.form['password']
        role     = request.form['role']
        name     = request.form['name'].strip()

        db = get_db()
        cursor = db.cursor(dictionary=True)

        # Check duplicate
        cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
        if cursor.fetchone():
            flash('Email already registered.', 'danger')
            cursor.close()
            db.close()
            return redirect(url_for('register'))

        hashed = generate_password_hash(password)

        # Base insert
        cursor.execute("""
            INSERT INTO users (id, name, email, password, role,
                company_name, description, location,
                skills, experience, resume,
                service_type, price, phone,
                rating, rating_count)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            email, name, email, hashed, role,
            request.form.get('company_name', ''),
            request.form.get('description', ''),
            request.form.get('location', ''),
            request.form.get('skills', ''),
            request.form.get('experience', ''),
            '',  # resume placeholder
            request.form.get('service_type', ''),
            request.form.get('price', ''),
            request.form.get('phone', ''),
            0, 0
        ))
        db.commit()

        # Handle resume upload
        resume_filename = ''
        if role == 'worker_job' and 'resume' in request.files:
            file = request.files['resume']
            if file.filename:
                resume_filename = secure_filename(f"{email}_{file.filename}")
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], resume_filename))
                cursor.execute("UPDATE users SET resume=%s WHERE id=%s", (resume_filename, email))
                db.commit()

        # Auto-add service worker to services table
        if role == 'worker_service':
            cursor.execute("""
                INSERT INTO services (worker_id, worker_name, service_type, experience, price, phone, rating, rating_count)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
            """, (
                email, name,
                request.form.get('service_type', ''),
                request.form.get('experience', ''),
                request.form.get('price', ''),
                request.form.get('phone', ''),
                0, 0
            ))
            db.commit()

        cursor.close()
        db.close()

        session['user_id'] = email
        flash(f'Welcome, {name}!', 'success')
        return redirect(url_for('dashboard'))

    return render_template('register.html')

# ─── Login ────────────────────────────────────────────────────────────────────
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email    = request.form['email'].strip().lower()
        password = request.form['password']

        db = get_db()
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        cursor.close()
        db.close()

        if user and check_password_hash(user['password'], password):
            session['user_id'] = email
            flash(f'Welcome back, {user["name"]}!', 'success')
            return redirect(url_for('dashboard'))
        flash('Invalid credentials.', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully.', 'info')
    return redirect(url_for('index'))

# ─── Dashboard ────────────────────────────────────────────────────────────────
@app.route('/dashboard')
@login_required
def dashboard():
    user = current_user()
    role = user['role']
    db   = get_db()
    cursor = db.cursor(dictionary=True)

    if role == 'company':
        cursor.execute("SELECT * FROM jobs WHERE company_id=%s ORDER BY posted_at DESC", (user['id'],))
        company_jobs = cursor.fetchall()

        job_ids = [j['id'] for j in company_jobs]
        applicants = []
        if job_ids:
            fmt = ','.join(['%s'] * len(job_ids))
            cursor.execute(f"SELECT * FROM job_applications WHERE job_id IN ({fmt}) ORDER BY applied_at DESC", job_ids)
            applicants = cursor.fetchall()

        # Fetch applicant user details
        all_applicant_users = {}
        for a in applicants:
            cursor.execute("SELECT * FROM users WHERE id=%s", (a['applicant_id'],))
            u = cursor.fetchone()
            if u:
                all_applicant_users[a['applicant_id']] = u

        cursor.close()
        db.close()
        return render_template('dashboard_company.html',
                               user=user,
                               jobs=company_jobs,
                               applicants=applicants,
                               all_users=all_applicant_users)

    elif role == 'worker_job':
        cursor.execute("SELECT * FROM jobs ORDER BY posted_at DESC")
        jobs = cursor.fetchall()

        cursor.execute("SELECT * FROM job_applications WHERE applicant_id=%s", (user['id'],))
        my_apps = cursor.fetchall()
        applied_ids = {a['job_id'] for a in my_apps}

        cursor.close()
        db.close()
        return render_template('dashboard_job_seeker.html',
                               user=user,
                               jobs=jobs,
                               my_apps=my_apps,
                               applied_ids=applied_ids)

    elif role == 'worker_service':
        cursor.execute("SELECT * FROM services WHERE worker_id=%s", (user['id'],))
        my_services = cursor.fetchall()

        cursor.execute("SELECT * FROM service_ratings WHERE worker_id=%s ORDER BY created_at DESC", (user['id'],))
        my_ratings = cursor.fetchall()

        cursor.close()
        db.close()
        return render_template('dashboard_service_worker.html',
                               user=user,
                               my_services=my_services,
                               my_ratings=my_ratings)

    elif role == 'customer':
        cursor.execute("SELECT * FROM services ORDER BY rating DESC")
        services = cursor.fetchall()

        cursor.close()
        db.close()
        return render_template('dashboard_customer.html', user=user, services=services)

    cursor.close()
    db.close()
    return redirect(url_for('index'))

# ─── Jobs ─────────────────────────────────────────────────────────────────────
@app.route('/jobs')
def job_list():
    query = request.args.get('q', '').strip()
    db = get_db()
    cursor = db.cursor(dictionary=True)

    if query:
        like = f"%{query}%"
        cursor.execute("""
            SELECT * FROM jobs
            WHERE title LIKE %s OR skills LIKE %s
            ORDER BY posted_at DESC
        """, (like, like))
    else:
        cursor.execute("SELECT * FROM jobs ORDER BY posted_at DESC")

    jobs = cursor.fetchall()
    cursor.close()
    db.close()
    return render_template('jobs.html', jobs=jobs, user=current_user(), query=query)

@app.route('/jobs/post', methods=['GET', 'POST'])
@login_required
@role_required('company')
def post_job():
    if request.method == 'POST':
        user = current_user()
        db = get_db()
        cursor = db.cursor()
        cursor.execute("""
            INSERT INTO jobs (company_id, company_name, title, skills, salary, location, description)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
        """, (
            user['id'],
            user.get('company_name') or user['name'],
            request.form['title'],
            request.form['skills'],
            request.form['salary'],
            request.form.get('location', ''),
            request.form.get('description', '')
        ))
        db.commit()
        cursor.close()
        db.close()
        flash('Job posted successfully!', 'success')
        return redirect(url_for('dashboard'))
    return render_template('post_job.html', user=current_user())

@app.route('/jobs/apply/<int:job_id>', methods=['POST'])
@login_required
@role_required('worker_job')
def apply_job(job_id):
    user = current_user()
    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute("SELECT id FROM job_applications WHERE job_id=%s AND applicant_id=%s",
                   (job_id, user['id']))
    if cursor.fetchone():
        flash('Already applied to this job.', 'info')
    else:
        cursor.execute("""
            INSERT INTO job_applications (job_id, applicant_id, applicant_name, status)
            VALUES (%s,%s,%s,'Pending')
        """, (job_id, user['id'], user['name']))
        db.commit()
        flash('Application submitted!', 'success')

    cursor.close()
    db.close()
    return redirect(url_for('dashboard'))

@app.route('/applicant/select/<int:app_id>')
@login_required
@role_required('company')
def select_applicant(app_id):
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute("UPDATE job_applications SET status='Selected' WHERE id=%s", (app_id,))
    db.commit()

    cursor.execute("SELECT applicant_name FROM job_applications WHERE id=%s", (app_id,))
    app = cursor.fetchone()
    cursor.close()
    db.close()

    if app:
        flash(f'{app["applicant_name"]} selected!', 'success')
    return redirect(url_for('dashboard'))

# ─── Services ─────────────────────────────────────────────────────────────────
@app.route('/services')
def service_list():
    stype = request.args.get('type', '').strip()
    db = get_db()
    cursor = db.cursor(dictionary=True)

    if stype:
        cursor.execute("SELECT * FROM services WHERE service_type LIKE %s ORDER BY rating DESC",
                       (f"%{stype}%",))
    else:
        cursor.execute("SELECT * FROM services ORDER BY rating DESC")
    services = cursor.fetchall()

    cursor.execute("SELECT DISTINCT service_type FROM services ORDER BY service_type")
    service_types = [row['service_type'] for row in cursor.fetchall()]

    cursor.close()
    db.close()
    return render_template('services.html',
                           services=services,
                           user=current_user(),
                           service_types=service_types,
                           selected_type=stype)

@app.route('/services/rate/<int:service_id>', methods=['POST'])
@login_required
@role_required('customer')
def rate_service(service_id):
    user   = current_user()
    rating = int(request.form['rating'])
    feedback = request.form.get('feedback', '')

    db = get_db()
    cursor = db.cursor(dictionary=True)

    # Get current service
    cursor.execute("SELECT * FROM services WHERE id=%s", (service_id,))
    svc = cursor.fetchone()

    if svc:
        new_count  = svc['rating_count'] + 1
        new_rating = round((svc['rating'] * svc['rating_count'] + rating) / new_count, 1)

        cursor.execute("UPDATE services SET rating=%s, rating_count=%s WHERE id=%s",
                       (new_rating, new_count, service_id))

        # Update user table too
        cursor.execute("SELECT rating, rating_count FROM users WHERE id=%s", (svc['worker_id'],))
        wu = cursor.fetchone()
        if wu:
            wc = wu['rating_count'] + 1
            wr = round((wu['rating'] * wu['rating_count'] + rating) / wc, 1)
            cursor.execute("UPDATE users SET rating=%s, rating_count=%s WHERE id=%s",
                           (wr, wc, svc['worker_id']))

        # Insert rating record
        cursor.execute("""
            INSERT INTO service_ratings (worker_id, customer_name, rating, feedback)
            VALUES (%s,%s,%s,%s)
        """, (svc['worker_id'], user['name'], rating, feedback))

        db.commit()
        flash('Rating submitted! Thank you.', 'success')

    cursor.close()
    db.close()
    return redirect(url_for('service_list'))

# ─── Profile ──────────────────────────────────────────────────────────────────
@app.route('/profile')
@login_required
def profile():
    return render_template('profile.html', user=current_user())

if __name__ == '__main__':
    app.run(debug=True, port=5000)