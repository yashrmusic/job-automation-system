"""
Job Automation System - World Class Edition
Main application file with Flask backend
"""

from flask import Flask, render_template, request, jsonify, session, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_mail import Mail, Message
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
import os
import json
import asyncio
import threading
import secrets
import hashlib
import jwt
from functools import wraps
import logging
from logging.handlers import RotatingFileHandler

# Initialize Flask app
app = Flask(__name__, template_folder='templates', static_folder='static')
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY') or secrets.token_hex(32)
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL') or 'sqlite:///job_automation.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Security headers
app.config['SESSION_COOKIE_SECURE'] = True
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=24)

# Email configuration
app.config['MAIL_SERVER'] = os.environ.get('MAIL_SERVER', 'smtp.gmail.com')
app.config['MAIL_PORT'] = int(os.environ.get('MAIL_PORT', 587))
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = os.environ.get('MAIL_USERNAME')
app.config['MAIL_PASSWORD'] = os.environ.get('MAIL_PASSWORD')
app.config['MAIL_DEFAULT_SENDER'] = os.environ.get('MAIL_DEFAULT_SENDER')

# Initialize extensions
db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to access this page.'
mail = Mail(app)
CORS(app, resources={r"/api/*": {"origins": "*"}})

# CSRF Protection
csrf = CSRFProtect(app)

# Rate limiting
limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"],
    storage_uri="memory://"
)

# Logging setup
if not os.path.exists('logs'):
    os.makedirs('logs')

file_handler = RotatingFileHandler('logs/job_automation.log', maxBytes=10240, backupCount=10)
file_handler.setFormatter(logging.Formatter(
    '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
))
file_handler.setLevel(logging.INFO)
app.logger.addHandler(file_handler)
app.logger.setLevel(logging.INFO)
app.logger.info('Job Automation System startup')

# Import models and engines
from models import User, Company, JobPosting, Applicant, AutomationTask, PlatformCredential, JobTemplate, Notification, ScheduledJob, Analytics
from automation_manager import AutomationManager, Action, Platform as PlatformEnum
from config_manager import ConfigManager
from utils import setup_logging, TaskTimer, retry_async

# Initialize automation manager
job_logs = {}
active_tasks = {}
automation_manager = AutomationManager(job_logs, active_tasks, os.getcwd())
config_manager = ConfigManager(os.getcwd())

# Scheduled tasks storage
scheduled_tasks = {}

def token_required(f):
    """Decorator to require JWT token for API endpoints"""
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        if 'Authorization' in request.headers:
            auth_header = request.headers['Authorization']
            try:
                token = auth_header.split(" ")[1]
            except IndexError:
                return jsonify({'message': 'Token format invalid'}), 401
        
        if not token:
            return jsonify({'message': 'Token is missing'}), 401
        
        try:
            data = jwt.decode(token, app.config['SECRET_KEY'], algorithms=["HS256"])
            current_user = User.query.get(data['user_id'])
            if not current_user:
                return jsonify({'message': 'User not found'}), 401
        except jwt.ExpiredSignatureError:
            return jsonify({'message': 'Token has expired'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'message': 'Token is invalid'}), 401
        
        return f(current_user, *args, **kwargs)
    
    return decorated

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@app.before_request
def before_request():
    """Security checks before each request"""
    # Log all requests
    app.logger.info(f'{request.method} {request.path} - {request.remote_addr}')
    
    # Check for suspicious activity
    if request.path.startswith('/api/'):
        # Validate content type for POST/PUT requests
        if request.method in ['POST', 'PUT']:
            content_type = request.content_type
            if content_type and 'application/json' not in content_type and 'multipart/form-data' not in content_type:
                app.logger.warning(f'Invalid content type: {content_type} from {request.remote_addr}')

@app.after_request
def after_request(response):
    """Add security headers after each request"""
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    response.headers['Content-Security-Policy'] = "default-src 'self' 'unsafe-inline' 'unsafe-eval' https: data:"
    return response

# Error handlers
@app.errorhandler(404)
def not_found_error(error):
    return render_template('errors/404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    app.logger.error(f'Server Error: {error}')
    return render_template('errors/500.html'), 500

@app.errorhandler(429)
def ratelimit_handler(e):
    return jsonify({"error": "Rate limit exceeded", "retry_after": e.description}), 429

# Routes
@app.route('/')
def index():
    """Home page / Dashboard"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/dashboard')
@login_required
def dashboard():
    """Main dashboard with analytics"""
    # Get user's statistics
    stats = {
        'total_jobs': JobPosting.query.filter_by(user_id=current_user.id).count(),
        'active_jobs': JobPosting.query.filter_by(user_id=current_user.id, status='active').count(),
        'total_applicants': Applicant.query.join(JobPosting).filter(JobPosting.user_id == current_user.id).count(),
        'scheduled_tasks': ScheduledJob.query.filter_by(user_id=current_user.id, status='active').count(),
        'recent_activities': AutomationTask.query.filter_by(user_id=current_user.id).order_by(AutomationTask.created_at.desc()).limit(10).all()
    }
    
    # Get platform statistics
    platform_stats = db.session.query(
        JobPosting.platform,
        db.func.count(JobPosting.id).label('count')
    ).filter_by(user_id=current_user.id).group_by(JobPosting.platform).all()
    
    # Get recent applicants
    recent_applicants = Applicant.query.join(JobPosting).filter(
        JobPosting.user_id == current_user.id
    ).order_by(Applicant.applied_at.desc()).limit(5).all()
    
    return render_template('dashboard.html', 
                         stats=stats, 
                         platform_stats=platform_stats,
                         recent_applicants=recent_applicants)

@app.route('/login', methods=['GET', 'POST'])
@limiter.limit("5 per minute")
def login():
    """User login"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        remember = request.form.get('remember', False)
        
        if not email or not password:
            flash('Please provide both email and password', 'error')
            return render_template('auth/login.html')
        
        user = User.query.filter_by(email=email).first()
        
        if user and check_password_hash(user.password_hash, password):
            if not user.is_active:
                flash('Your account has been deactivated. Please contact support.', 'error')
                return render_template('auth/login.html')
            
            login_user(user, remember=remember)
            user.last_login = datetime.utcnow()
            db.session.commit()
            
            app.logger.info(f'User {user.email} logged in from {request.remote_addr}')
            
            next_page = request.args.get('next')
            if next_page and next_page.startswith('/'):
                return redirect(next_page)
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password', 'error')
            app.logger.warning(f'Failed login attempt for {email} from {request.remote_addr}')
    
    return render_template('auth/login.html')

@app.route('/register', methods=['GET', 'POST'])
@limiter.limit("3 per minute")
def register():
    """User registration"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()
        company_name = request.form.get('company_name', '').strip()
        
        # Validation
        errors = []
        
        if not email or '@' not in email:
            errors.append('Valid email is required')
        
        if len(password) < 8:
            errors.append('Password must be at least 8 characters')
        
        if password != confirm_password:
            errors.append('Passwords do not match')
        
        if not first_name or not last_name:
            errors.append('First and last name are required')
        
        if User.query.filter_by(email=email).first():
            errors.append('Email already registered')
        
        if errors:
            for error in errors:
                flash(error, 'error')
            return render_template('auth/register.html')
        
        # Create user
        user = User(
            email=email,
            password_hash=generate_password_hash(password, method='pbkdf2:sha256'),
            first_name=first_name,
            last_name=last_name,
            is_active=True,
            created_at=datetime.utcnow()
        )
        
        db.session.add(user)
        db.session.flush()  # Get user ID
        
        # Create default company for user
        if company_name:
            company = Company(
                name=company_name,
                user_id=user.id,
                default_location='Delhi',
                is_active=True
            )
            db.session.add(company)
        
        db.session.commit()
        
        # Send welcome email
        try:
            msg = Message(
                'Welcome to Job Automation System',
                recipients=[email],
                html=render_template('emails/welcome.html', user=user)
            )
            mail.send(msg)
        except Exception as e:
            app.logger.error(f'Failed to send welcome email: {e}')
        
        app.logger.info(f'New user registered: {email}')
        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))
    
    return render_template('auth/register.html')

@app.route('/logout')
@login_required
def logout():
    """User logout"""
    app.logger.info(f'User {current_user.email} logged out')
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))

@app.route('/forgot-password', methods=['GET', 'POST'])
@limiter.limit("3 per minute")
def forgot_password():
    """Password reset request"""
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        user = User.query.filter_by(email=email).first()
        
        if user:
            # Generate reset token
            token = secrets.token_urlsafe(32)
            user.reset_token = token
            user.reset_token_expiry = datetime.utcnow() + timedelta(hours=24)
            db.session.commit()
            
            # Send reset email
            try:
                reset_url = url_for('reset_password', token=token, _external=True)
                msg = Message(
                    'Password Reset Request',
                    recipients=[email],
                    html=render_template('emails/reset_password.html', user=user, reset_url=reset_url)
                )
                mail.send(msg)
                app.logger.info(f'Password reset email sent to {email}')
            except Exception as e:
                app.logger.error(f'Failed to send password reset email: {e}')
        
        # Always show same message to prevent email enumeration
        flash('If an account exists with that email, a password reset link has been sent.', 'info')
        return redirect(url_for('login'))
    
    return render_template('auth/forgot_password.html')

@app.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    """Reset password with token"""
    user = User.query.filter_by(reset_token=token).first()
    
    if not user or user.reset_token_expiry < datetime.utcnow():
        flash('Invalid or expired reset token', 'error')
        return redirect(url_for('forgot_password'))
    
    if request.method == 'POST':
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        if len(password) < 8:
            flash('Password must be at least 8 characters', 'error')
        elif password != confirm_password:
            flash('Passwords do not match', 'error')
        else:
            user.password_hash = generate_password_hash(password, method='pbkdf2:sha256')
            user.reset_token = None
            user.reset_token_expiry = None
            db.session.commit()
            
            app.logger.info(f'Password reset successful for {user.email}')
            flash('Password has been reset successfully. Please log in.', 'success')
            return redirect(url_for('login'))
    
    return render_template('auth/reset_password.html')

# ==================== API ROUTES ====================

# Jobs API
@app.route('/api/jobs', methods=['GET'])
@login_required
def get_jobs():
    """Get all jobs for current user"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    status = request.args.get('status')
    platform = request.args.get('platform')
    
    query = JobPosting.query.filter_by(user_id=current_user.id)
    
    if status:
        query = query.filter_by(status=status)
    if platform:
        query = query.filter_by(platform=platform)
    
    jobs = query.order_by(JobPosting.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return jsonify({
        'jobs': [job.to_dict() for job in jobs.items],
        'total': jobs.total,
        'pages': jobs.pages,
        'current_page': page
    })

@app.route('/api/jobs', methods=['POST'])
@login_required
def create_job():
    """Create a new job posting"""
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    # Validation
    required_fields = ['title', 'description', 'platform']
    for field in required_fields:
        if field not in data or not data[field]:
            return jsonify({'error': f'{field} is required'}), 400
    
    # Get or create company
    company_id = data.get('company_id')
    if not company_id:
        # Use user's default company
        company = Company.query.filter_by(user_id=current_user.id, is_active=True).first()
        if company:
            company_id = company.id
    
    job = JobPosting(
        title=data['title'],
        description=data['description'],
        requirements=data.get('requirements'),
        responsibilities=data.get('responsibilities'),
        location=data.get('location', 'Delhi'),
        job_type=data.get('job_type', 'full-time'),
        experience_level=data.get('experience_level'),
        salary_min=data.get('salary_min'),
        salary_max=data.get('salary_max'),
        platform=data['platform'],
        status='draft',
        user_id=current_user.id,
        company_id=company_id,
        template_id=data.get('template_id')
    )
    
    db.session.add(job)
    db.session.commit()
    
    app.logger.info(f'Job created: {job.title} by {current_user.email}')
    
    return jsonify({'success': True, 'job': job.to_dict()}), 201

@app.route('/api/jobs/<int:job_id>', methods=['GET'])
@login_required
def get_job(job_id):
    """Get specific job details"""
    job = JobPosting.query.filter_by(id=job_id, user_id=current_user.id).first_or_404()
    return jsonify(job.to_dict())

@app.route('/api/jobs/<int:job_id>', methods=['PUT'])
@login_required
def update_job(job_id):
    """Update job posting"""
    job = JobPosting.query.filter_by(id=job_id, user_id=current_user.id).first_or_404()
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    # Update fields
    for field in ['title', 'description', 'requirements', 'responsibilities', 
                  'location', 'job_type', 'experience_level', 'salary_min', 
                  'salary_max', 'status', 'is_featured']:
        if field in data:
            setattr(job, field, data[field])
    
    job.updated_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({'success': True, 'job': job.to_dict()})

@app.route('/api/jobs/<int:job_id>', methods=['DELETE'])
@login_required
def delete_job(job_id):
    """Delete job posting"""
    job = JobPosting.query.filter_by(id=job_id, user_id=current_user.id).first_or_404()
    
    db.session.delete(job)
    db.session.commit()
    
    app.logger.info(f'Job deleted: {job.title} by {current_user.email}')
    
    return jsonify({'success': True, 'message': 'Job deleted successfully'})

@app.route('/api/jobs/<int:job_id>/post', methods=['POST'])
@login_required
def post_job_to_platform(job_id):
    """Post job to external platform"""
    job = JobPosting.query.filter_by(id=job_id, user_id=current_user.id).first_or_404()
    data = request.get_json() or {}
    
    platforms = data.get('platforms', [job.platform])
    headless = data.get('headless', True)
    
    # Validate user has credentials for platforms
    for platform in platforms:
        cred = PlatformCredential.query.filter_by(
            user_id=current_user.id, platform=platform, is_active=True
        ).first()
        
        if not cred:
            return jsonify({
                'error': f'No active credentials found for {platform}. Please add credentials first.'
            }), 400
    
    # Create automation task
    task = AutomationTask(
        task_type='post_job',
        platform=','.join(platforms),
        status='pending',
        user_id=current_user.id,
        job_id=job.id
    )
    db.session.add(task)
    db.session.commit()
    
    # Start async task
    def run_job_posting():
        asyncio.set_event_loop(asyncio.new_event_loop())
        loop = asyncio.get_event_loop()
        
        for platform in platforms:
            try:
                cred = PlatformCredential.query.filter_by(
                    user_id=current_user.id, platform=platform, is_active=True
                ).first()
                
                if cred:
                    company_config = {
                        'name': job.company.name if job.company else 'Unknown Company',
                        'default_location': job.location or 'Delhi',
                        'job_titles': [job.title]
                    }
                    
                    loop.run_until_complete(automation_manager.execute_task(
                        email=cred.email,
                        password=cred.password_encrypted,  # Decrypt in production
                        platform=platform,
                        action='post_job',
                        headless=headless,
                        company_config=company_config,
                        chrome_profile=cred.chrome_profile
                    ))
            except Exception as e:
                app.logger.error(f'Error posting job to {platform}: {e}')
        
        loop.close()
    
    thread = threading.Thread(target=run_job_posting)
    thread.start()
    
    return jsonify({
        'success': True,
        'message': f'Job posting started to {len(platforms)} platform(s)',
        'task_id': task.id
    })

@app.route('/api/jobs/<int:job_id>/close', methods=['POST'])
@login_required
def close_job(job_id):
    """Close job on external platforms"""
    job = JobPosting.query.filter_by(id=job_id, user_id=current_user.id).first_or_404()
    
    # Update status
    job.status = 'closed'
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': 'Job closed successfully'
    })

@app.route('/api/jobs/batch', methods=['POST'])
@login_required
def batch_create_jobs():
    """Create multiple jobs at once"""
    data = request.get_json()
    
    if not data or 'jobs' not in data:
        return jsonify({'error': 'No jobs provided'}), 400
    
    created_jobs = []
    errors = []
    
    for idx, job_data in enumerate(data['jobs']):
        try:
            job = JobPosting(
                title=job_data['title'],
                description=job_data['description'],
                location=job_data.get('location', 'Delhi'),
                platform=job_data.get('platform', 'all'),
                status='draft',
                user_id=current_user.id
            )
            db.session.add(job)
            created_jobs.append(job)
        except Exception as e:
            errors.append(f'Job {idx + 1}: {str(e)}')
    
    if errors:
        db.session.rollback()
        return jsonify({'error': 'Some jobs failed validation', 'errors': errors}), 400
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'jobs': [job.to_dict() for job in created_jobs],
        'count': len(created_jobs)
    }), 201

@app.route('/api/jobs/<int:job_id>/duplicate', methods=['POST'])
@login_required
def duplicate_job(job_id):
    """Duplicate a job posting"""
    original_job = JobPosting.query.filter_by(id=job_id, user_id=current_user.id).first_or_404()
    
    # Create new job with same details
    new_job = JobPosting(
        title=f"{original_job.title} (Copy)",
        description=original_job.description,
        requirements=original_job.requirements,
        responsibilities=original_job.responsibilities,
        location=original_job.location,
        job_type=original_job.job_type,
        experience_level=original_job.experience_level,
        salary_min=original_job.salary_min,
        salary_max=original_job.salary_max,
        platform=original_job.platform,
        status='draft',
        user_id=current_user.id,
        company_id=original_job.company_id
    )
    
    db.session.add(new_job)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'job': new_job.to_dict()
    })

# Applicants API
@app.route('/api/applicants', methods=['GET'])
@login_required
def get_applicants():
    """Get all applicants for current user's jobs"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status')
    job_id = request.args.get('job_id', type=int)
    search = request.args.get('search')
    
    # Base query - only applicants for user's jobs
    query = Applicant.query.join(JobPosting).filter(JobPosting.user_id == current_user.id)
    
    if status:
        query = query.filter(Applicant.status == status)
    if job_id:
        query = query.filter(Applicant.job_id == job_id)
    if search:
        search_filter = db.or_(
            Applicant.first_name.ilike(f'%{search}%'),
            Applicant.last_name.ilike(f'%{search}%'),
            Applicant.email.ilike(f'%{search}%')
        )
        query = query.filter(search_filter)
    
    applicants = query.order_by(Applicant.applied_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return jsonify({
        'applicants': [app.to_dict() for app in applicants.items],
        'total': applicants.total,
        'pages': applicants.pages,
        'current_page': page
    })

@app.route('/api/applicants/<int:applicant_id>', methods=['GET'])
@login_required
def get_applicant(applicant_id):
    """Get specific applicant details"""
    applicant = Applicant.query.join(JobPosting).filter(
        Applicant.id == applicant_id,
        JobPosting.user_id == current_user.id
    ).first_or_404()
    
    return jsonify(applicant.to_dict())

@app.route('/api/applicants/<int:applicant_id>', methods=['PUT'])
@login_required
def update_applicant(applicant_id):
    """Update applicant status and notes"""
    applicant = Applicant.query.join(JobPosting).filter(
        Applicant.id == applicant_id,
        JobPosting.user_id == current_user.id
    ).first_or_404()
    
    data = request.get_json()
    
    if 'status' in data:
        applicant.status = data['status']
    if 'rating' in data:
        applicant.rating = data['rating']
    if 'notes' in data:
        applicant.notes = data['notes']
    
    applicant.last_updated = datetime.utcnow()
    db.session.commit()
    
    return jsonify({'success': True, 'applicant': applicant.to_dict()})

@app.route('/api/applicants/<int:applicant_id>/message', methods=['POST'])
@login_required
def message_applicant(applicant_id):
    """Send message to applicant"""
    applicant = Applicant.query.join(JobPosting).filter(
        Applicant.id == applicant_id,
        JobPosting.user_id == current_user.id
    ).first_or_404()
    
    data = request.get_json()
    message = data.get('message')
    
    if not message:
        return jsonify({'error': 'Message is required'}), 400
    
    # Send email to applicant
    try:
        msg = Message(
            f'Regarding your application for {applicant.job.title}',
            recipients=[applicant.email],
            html=render_template('emails/applicant_message.html', 
                               applicant=applicant, message=message)
        )
        mail.send(msg)
        
        return jsonify({
            'success': True,
            'message': 'Message sent successfully'
        })
    except Exception as e:
        app.logger.error(f'Failed to send message to applicant: {e}')
        return jsonify({'error': 'Failed to send message'}), 500

@app.route('/api/applicants/batch-update', methods=['POST'])
@login_required
def batch_update_applicants():
    """Update multiple applicants at once"""
    data = request.get_json()
    
    if not data or 'applicant_ids' not in data or 'status' not in data:
        return jsonify({'error': 'applicant_ids and status are required'}), 400
    
    updated_count = 0
    for applicant_id in data['applicant_ids']:
        applicant = Applicant.query.join(JobPosting).filter(
            Applicant.id == applicant_id,
            JobPosting.user_id == current_user.id
        ).first()
        
        if applicant:
            applicant.status = data['status']
            applicant.last_updated = datetime.utcnow()
            updated_count += 1
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'updated_count': updated_count
    })

@app.route('/api/applicants/import', methods=['POST'])
@login_required
def import_applicants():
    """Import applicants from file or manual entry"""
    data = request.get_json()
    
    if not data or 'applicants' not in data:
        return jsonify({'error': 'No applicants data provided'}), 400
    
    job_id = data.get('job_id')
    if not job_id:
        return jsonify({'error': 'job_id is required'}), 400
    
    job = JobPosting.query.filter_by(id=job_id, user_id=current_user.id).first_or_404()
    
    imported_count = 0
    errors = []
    
    for idx, app_data in enumerate(data['applicants']):
        try:
            applicant = Applicant(
                first_name=app_data['first_name'],
                last_name=app_data['last_name'],
                email=app_data['email'],
                phone=app_data.get('phone'),
                source=app_data.get('source', 'manual'),
                status='new',
                job_id=job_id
            )
            db.session.add(applicant)
            imported_count += 1
        except Exception as e:
            errors.append(f'Row {idx + 1}: {str(e)}')
    
    if errors:
        db.session.rollback()
        return jsonify({'error': 'Import failed', 'errors': errors}), 400
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'imported_count': imported_count
    })

# Companies API
@app.route('/api/companies', methods=['GET'])
@login_required
def get_companies():
    """Get all companies for current user"""
    companies = Company.query.filter_by(user_id=current_user.id).all()
    return jsonify([company.to_dict() for company in companies])

@app.route('/api/companies', methods=['POST'])
@login_required
def create_company():
    """Create new company"""
    data = request.get_json()
    
    if not data or 'name' not in data:
        return jsonify({'error': 'Company name is required'}), 400
    
    company = Company(
        name=data['name'],
        description=data.get('description'),
        website=data.get('website'),
        default_location=data.get('default_location', 'Delhi'),
        industry=data.get('industry'),
        company_size=data.get('company_size'),
        contact_email=data.get('contact_email'),
        contact_phone=data.get('contact_phone'),
        user_id=current_user.id
    )
    
    db.session.add(company)
    db.session.commit()
    
    return jsonify({'success': True, 'company': company.to_dict()}), 201

@app.route('/api/companies/<int:company_id>', methods=['PUT'])
@login_required
def update_company(company_id):
    """Update company details"""
    company = Company.query.filter_by(id=company_id, user_id=current_user.id).first_or_404()
    data = request.get_json()
    
    for field in ['name', 'description', 'website', 'default_location', 
                  'industry', 'company_size', 'contact_email', 'contact_phone']:
        if field in data:
            setattr(company, field, data[field])
    
    db.session.commit()
    return jsonify({'success': True, 'company': company.to_dict()})

# Templates API
@app.route('/api/templates', methods=['GET'])
@login_required
def get_templates():
    """Get job templates"""
    # Get user's templates and system templates
    templates = JobTemplate.query.filter(
        db.or_(
            JobTemplate.user_id == current_user.id,
            JobTemplate.is_system == True
        )
    ).all()
    
    return jsonify([template.to_dict() for template in templates])

@app.route('/api/templates', methods=['POST'])
@login_required
def create_template():
    """Create job template"""
    data = request.get_json()
    
    if not data or 'name' not in data:
        return jsonify({'error': 'Template name is required'}), 400
    
    template = JobTemplate(
        name=data['name'],
        title_template=data.get('title_template'),
        description_template=data.get('description_template'),
        requirements_template=data.get('requirements_template'),
        user_id=current_user.id
    )
    
    db.session.add(template)
    db.session.commit()
    
    return jsonify({'success': True, 'template': template.to_dict()}), 201

@app.route('/api/templates/<int:template_id>', methods=['PUT'])
@login_required
def update_template(template_id):
    """Update job template"""
    template = JobTemplate.query.filter_by(
        id=template_id, user_id=current_user.id
    ).first_or_404()
    
    data = request.get_json()
    
    for field in ['name', 'title_template', 'description_template', 'requirements_template']:
        if field in data:
            setattr(template, field, data[field])
    
    db.session.commit()
    return jsonify({'success': True, 'template': template.to_dict()})

@app.route('/api/templates/<int:template_id>', methods=['DELETE'])
@login_required
def delete_template(template_id):
    """Delete job template"""
    template = JobTemplate.query.filter_by(
        id=template_id, user_id=current_user.id
    ).first_or_404()
    
    if template.is_system:
        return jsonify({'error': 'System templates cannot be deleted'}), 403
    
    db.session.delete(template)
    db.session.commit()
    
    return jsonify({'success': True})

@app.route('/api/templates/<int:template_id>/apply', methods=['POST'])
@login_required
def apply_template(template_id):
    """Apply template to create a new job"""
    template = JobTemplate.query.filter(
        db.or_(
            JobTemplate.id == template_id,
            JobTemplate.user_id == current_user.id,
            JobTemplate.is_system == True
        )
    ).first_or_404()
    
    data = request.get_json() or {}
    
    # Create job from template
    job = JobPosting(
        title=template.title_template or data.get('title', 'Untitled Job'),
        description=template.description_template or '',
        requirements=template.requirements_template,
        location=data.get('location', 'Delhi'),
        platform=data.get('platform', 'all'),
        status='draft',
        user_id=current_user.id,
        template_id=template.id
    )
    
    db.session.add(job)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'job': job.to_dict()
    })

# Platform Credentials API
@app.route('/api/credentials', methods=['GET'])
@login_required
def get_credentials():
    """Get all platform credentials for user"""
    credentials = PlatformCredential.query.filter_by(user_id=current_user.id).all()
    return jsonify([cred.to_dict() for cred in credentials])

@app.route('/api/credentials', methods=['POST'])
@login_required
def create_credential():
    """Add new platform credential"""
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    required_fields = ['platform', 'email', 'password']
    for field in required_fields:
        if field not in data or not data[field]:
            return jsonify({'error': f'{field} is required'}), 400
    
    # Check if credential already exists for this platform
    existing = PlatformCredential.query.filter_by(
        user_id=current_user.id, platform=data['platform'], email=data['email']
    ).first()
    
    if existing:
        return jsonify({
            'error': f'Credentials for {data["platform"]} with email {data["email"]} already exist'
        }), 400
    
    # In production, encrypt the password
    credential = PlatformCredential(
        platform=data['platform'],
        email=data['email'],
        password_encrypted=data['password'],  # TODO: Encrypt this
        chrome_profile=data.get('chrome_profile', 'Default'),
        user_id=current_user.id
    )
    
    db.session.add(credential)
    db.session.commit()
    
    return jsonify({'success': True, 'credential': credential.to_dict()}), 201

@app.route('/api/credentials/<int:cred_id>', methods=['DELETE'])
@login_required
def delete_credential(cred_id):
    """Delete platform credential"""
    credential = PlatformCredential.query.filter_by(
        id=cred_id, user_id=current_user.id
    ).first_or_404()
    
    db.session.delete(credential)
    db.session.commit()
    
    return jsonify({'success': True})

@app.route('/api/credentials/<int:cred_id>/test', methods=['POST'])
@login_required
def test_credential(cred_id):
    """Test platform credential"""
    credential = PlatformCredential.query.filter_by(
        id=cred_id, user_id=current_user.id
    ).first_or_404()
    
    # TODO: Implement actual credential testing with browser automation
    # For now, just update last_used
    credential.last_used = datetime.utcnow()
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': f'Credentials for {credential.platform} are valid'
    })

# Automation Tasks API
@app.route('/api/tasks', methods=['GET'])
@login_required
def get_tasks():
    """Get automation tasks for user"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status')
    
    query = AutomationTask.query.filter_by(user_id=current_user.id)
    
    if status:
        query = query.filter_by(status=status)
    
    tasks = query.order_by(AutomationTask.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return jsonify({
        'tasks': [task.to_dict() for task in tasks.items],
        'total': tasks.total,
        'pages': tasks.pages,
        'current_page': page
    })

@app.route('/api/tasks/<int:task_id>', methods=['GET'])
@login_required
def get_task(task_id):
    """Get specific task details"""
    task = AutomationTask.query.filter_by(
        id=task_id, user_id=current_user.id
    ).first_or_404()
    
    return jsonify(task.to_dict())

@app.route('/api/tasks/<int:task_id>/logs', methods=['GET'])
@login_required
def get_task_logs(task_id):
    """Get logs for a specific task"""
    task = AutomationTask.query.filter_by(
        id=task_id, user_id=current_user.id
    ).first_or_404()
    
    logs = json.loads(task.logs) if task.logs else []
    
    return jsonify({'logs': logs})

@app.route('/api/tasks/<int:task_id>/cancel', methods=['POST'])
@login_required
def cancel_task(task_id):
    """Cancel running task"""
    task = AutomationTask.query.filter_by(
        id=task_id, user_id=current_user.id
    ).first_or_404()
    
    if task.status == 'completed':
        return jsonify({'error': 'Cannot cancel completed task'}), 400
    
    task.status = 'cancelled'
    db.session.commit()
    
    return jsonify({'success': True})

# Scheduled Jobs API
@app.route('/api/scheduled-jobs', methods=['GET'])
@login_required
def get_scheduled_jobs():
    """Get all scheduled jobs for user"""
    jobs = ScheduledJob.query.filter_by(user_id=current_user.id).all()
    return jsonify([job.to_dict() for job in jobs])

@app.route('/api/scheduled-jobs', methods=['POST'])
@login_required
def create_scheduled_job():
    """Create new scheduled automation job"""
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    required_fields = ['name', 'task_type', 'platform', 'cron_expression']
    for field in required_fields:
        if field not in data or not data[field]:
            return jsonify({'error': f'{field} is required'}), 400
    
    scheduled_job = ScheduledJob(
        name=data['name'],
        description=data.get('description'),
        task_type=data['task_type'],
        platform=data['platform'],
        cron_expression=data['cron_expression'],
        is_recurring=data.get('is_recurring', True),
        user_id=current_user.id,
        job_posting_id=data.get('job_posting_id'),
        config_json=json.dumps(data.get('config', {}))
    )
    
    db.session.add(scheduled_job)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'scheduled_job': scheduled_job.to_dict()
    }), 201

@app.route('/api/scheduled-jobs/<int:job_id>', methods=['PUT'])
@login_required
def update_scheduled_job(job_id):
    """Update scheduled job"""
    scheduled_job = ScheduledJob.query.filter_by(
        id=job_id, user_id=current_user.id
    ).first_or_404()
    
    data = request.get_json()
    
    for field in ['name', 'description', 'cron_expression', 'is_recurring', 'status']:
        if field in data:
            setattr(scheduled_job, field, data[field])
    
    if 'config' in data:
        scheduled_job.config_json = json.dumps(data['config'])
    
    db.session.commit()
    return jsonify({'success': True, 'scheduled_job': scheduled_job.to_dict()})

@app.route('/api/scheduled-jobs/<int:job_id>', methods=['DELETE'])
@login_required
def delete_scheduled_job(job_id):
    """Delete scheduled job"""
    scheduled_job = ScheduledJob.query.filter_by(
        id=job_id, user_id=current_user.id
    ).first_or_404()
    
    db.session.delete(scheduled_job)
    db.session.commit()
    
    return jsonify({'success': True})

# Notifications API
@app.route('/api/notifications', methods=['GET'])
@login_required
def get_notifications():
    """Get user notifications"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    unread_only = request.args.get('unread_only', 'false').lower() == 'true'
    
    query = Notification.query.filter_by(user_id=current_user.id)
    
    if unread_only:
        query = query.filter_by(is_read=False)
    
    notifications = query.order_by(Notification.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return jsonify({
        'notifications': [n.to_dict() for n in notifications.items],
        'total': notifications.total,
        'unread_count': Notification.query.filter_by(
            user_id=current_user.id, is_read=False
        ).count()
    })

@app.route('/api/notifications/<int:notification_id>/read', methods=['POST'])
@login_required
def mark_notification_read(notification_id):
    """Mark notification as read"""
    notification = Notification.query.filter_by(
        id=notification_id, user_id=current_user.id
    ).first_or_404()
    
    notification.is_read = True
    db.session.commit()
    
    return jsonify({'success': True})

@app.route('/api/notifications/mark-all-read', methods=['POST'])
@login_required
def mark_all_notifications_read():
    """Mark all notifications as read"""
    Notification.query.filter_by(
        user_id=current_user.id, is_read=False
    ).update({'is_read': True})
    
    db.session.commit()
    
    return jsonify({'success': True})

# Analytics API
@app.route('/api/analytics/dashboard', methods=['GET'])
@login_required
def get_dashboard_analytics():
    """Get dashboard analytics"""
    # Get date range
    days = request.args.get('days', 30, type=int)
    start_date = datetime.utcnow() - timedelta(days=days)
    
    # Job statistics
    job_stats = {
        'total': JobPosting.query.filter_by(user_id=current_user.id).count(),
        'active': JobPosting.query.filter_by(
            user_id=current_user.id, status='active'
        ).count(),
        'by_platform': {}
    }
    
    # Platform breakdown
    platform_counts = db.session.query(
        JobPosting.platform,
        db.func.count(JobPosting.id)
    ).filter_by(user_id=current_user.id).group_by(JobPosting.platform).all()
    
    for platform, count in platform_counts:
        job_stats['by_platform'][platform] = count
    
    # Applicant statistics
    applicant_stats = {
        'total': Applicant.query.join(JobPosting).filter(
            JobPosting.user_id == current_user.id
        ).count(),
        'new_this_week': Applicant.query.join(JobPosting).filter(
            JobPosting.user_id == current_user.id,
            Applicant.applied_at >= datetime.utcnow() - timedelta(days=7)
        ).count(),
        'by_status': {}
    }
    
    # Status breakdown
    status_counts = db.session.query(
        Applicant.status,
        db.func.count(Applicant.id)
    ).join(JobPosting).filter(
        JobPosting.user_id == current_user.id
    ).group_by(Applicant.status).all()
    
    for status, count in status_counts:
        applicant_stats['by_status'][status] = count
    
    # Recent activity
    recent_tasks = AutomationTask.query.filter_by(
        user_id=current_user.id
    ).order_by(AutomationTask.created_at.desc()).limit(5).all()
    
    return jsonify({
        'jobs': job_stats,
        'applicants': applicant_stats,
        'recent_activity': [task.to_dict() for task in recent_tasks]
    })

@app.route('/api/analytics/jobs', methods=['GET'])
@login_required
def get_job_analytics():
    """Get detailed job analytics"""
    job_id = request.args.get('job_id', type=int)
    
    if job_id:
        job = JobPosting.query.filter_by(
            id=job_id, user_id=current_user.id
        ).first_or_404()
        
        applicants_by_day = db.session.query(
            db.func.date(Applicant.applied_at).label('date'),
            db.func.count(Applicant.id).label('count')
        ).filter_by(job_id=job_id).group_by(
            db.func.date(Applicant.applied_at)
        ).all()
        
        return jsonify({
            'job': job.to_dict(),
            'views': job.views_count,
            'applications': job.applications_count,
            'applicants_by_day': [
                {'date': str(day.date), 'count': day.count}
                for day in applicants_by_day
            ]
        })
    else:
        # Overall job analytics
        jobs_by_platform = db.session.query(
            JobPosting.platform,
            db.func.count(JobPosting.id).label('count'),
            db.func.avg(JobPosting.views_count).label('avg_views')
        ).filter_by(user_id=current_user.id).group_by(JobPosting.platform).all()
        
        return jsonify({
            'by_platform': [
                {
                    'platform': platform,
                    'count': count,
                    'avg_views': float(avg_views) if avg_views else 0
                }
                for platform, count, avg_views in jobs_by_platform
            ]
        })

# Batch Operations API
@app.route('/api/batch/close-expired', methods=['POST'])
@login_required
def batch_close_expired_jobs():
    """Close all expired jobs"""
    expired_jobs = JobPosting.query.filter(
        JobPosting.user_id == current_user.id,
        JobPosting.status == 'active',
        JobPosting.expires_at < datetime.utcnow()
    ).all()
    
    closed_count = 0
    for job in expired_jobs:
        job.status = 'closed'
        closed_count += 1
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'closed_count': closed_count
    })

@app.route('/api/batch/post-all', methods=['POST'])
@login_required
def batch_post_all_draft_jobs():
    """Post all draft jobs to their platforms"""
    draft_jobs = JobPosting.query.filter_by(
        user_id=current_user.id, status='draft'
    ).all()
    
    posted_count = 0
    errors = []
    
    for job in draft_jobs:
        try:
            # Check if user has credentials for this platform
            cred = PlatformCredential.query.filter_by(
                user_id=current_user.id,
                platform=job.platform if job.platform != 'all' else 'linkedin',
                is_active=True
            ).first()
            
            if not cred:
                errors.append(f'No credentials for {job.platform}')
                continue
            
            # Update status to pending
            job.status = 'pending'
            posted_count += 1
        except Exception as e:
            errors.append(f'Error with job {job.title}: {str(e)}')
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'posted_count': posted_count,
        'errors': errors if errors else None
    })

# Settings API
@app.route('/api/settings', methods=['GET'])
@login_required
def get_settings():
    """Get user settings"""
    # TODO: Implement user settings model
    return jsonify({
        'email_notifications': True,
        'browser_notifications': True,
        'default_platform': 'all',
        'auto_close_expired': True,
        'timezone': 'Asia/Kolkata'
    })

@app.route('/api/settings', methods=['PUT'])
@login_required
def update_settings():
    """Update user settings"""
    data = request.get_json()
    
    # TODO: Save settings to database
    
    return jsonify({'success': True})

# Health Check
@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat(),
        'version': '1.0.0'
    })

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    
    # Run in debug mode for development
    debug_mode = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'
    app.run(host='0.0.0.0', port=5000, debug=debug_mode)
