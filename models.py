"""
Database Models for Job Automation System
"""

from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime, timedelta
import json
from enum import Enum as PyEnum

db = SQLAlchemy()

class UserRole(PyEnum):
    ADMIN = 'admin'
    USER = 'user'
    MANAGER = 'manager'

class JobStatus(PyEnum):
    DRAFT = 'draft'
    ACTIVE = 'active'
    PAUSED = 'paused'
    CLOSED = 'closed'
    EXPIRED = 'expired'

class Platform(PyEnum):
    LINKEDIN = 'linkedin'
    INTERNSHALA = 'internshala'
    NAUKRI = 'naukri'
    ALL = 'all'

class TaskStatus(PyEnum):
    PENDING = 'pending'
    RUNNING = 'running'
    COMPLETED = 'completed'
    FAILED = 'failed'
    CANCELLED = 'cancelled'

class ApplicantStatus(PyEnum):
    NEW = 'new'
    SCREENING = 'screening'
    INTERVIEW = 'interview'
    OFFER = 'offer'
    HIRED = 'hired'
    REJECTED = 'rejected'

class User(db.Model, UserMixin):
    """User model"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    role = db.Column(db.String(20), default='user')
    is_active = db.Column(db.Boolean, default=True)
    email_verified = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    reset_token = db.Column(db.String(100))
    reset_token_expiry = db.Column(db.DateTime)
    
    # Relationships
    companies = db.relationship('Company', backref='owner', lazy='dynamic', cascade='all, delete-orphan')
    job_postings = db.relationship('JobPosting', backref='creator', lazy='dynamic', cascade='all, delete-orphan')
    credentials = db.relationship('PlatformCredential', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    templates = db.relationship('JobTemplate', backref='creator', lazy='dynamic', cascade='all, delete-orphan')
    scheduled_jobs = db.relationship('ScheduledJob', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    notifications = db.relationship('Notification', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    
    def get_full_name(self):
        return f"{self.first_name} {self.last_name}"
    
    def to_dict(self):
        return {
            'id': self.id,
            'email': self.email,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'role': self.role,
            'is_active': self.is_active,
            'email_verified': self.email_verified,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'last_login': self.last_login.isoformat() if self.last_login else None
        }

class Company(db.Model):
    """Company/Organization model"""
    __tablename__ = 'companies'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    website = db.Column(db.String(200))
    logo_url = db.Column(db.String(500))
    default_location = db.Column(db.String(100), default='Delhi')
    industry = db.Column(db.String(50))
    company_size = db.Column(db.String(20))
    contact_email = db.Column(db.String(120))
    contact_phone = db.Column(db.String(20))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    # Relationships
    job_postings = db.relationship('JobPosting', backref='company', lazy='dynamic')
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'website': self.website,
            'logo_url': self.logo_url,
            'default_location': self.default_location,
            'industry': self.industry,
            'company_size': self.company_size,
            'contact_email': self.contact_email,
            'contact_phone': self.contact_phone,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class JobPosting(db.Model):
    """Job posting model"""
    __tablename__ = 'job_postings'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    requirements = db.Column(db.Text)
    responsibilities = db.Column(db.Text)
    location = db.Column(db.String(100))
    job_type = db.Column(db.String(50))  # full-time, part-time, internship, contract
    experience_level = db.Column(db.String(50))  # entry, mid, senior
    salary_min = db.Column(db.Integer)
    salary_max = db.Column(db.Integer)
    salary_currency = db.Column(db.String(3), default='INR')
    platform = db.Column(db.String(50), nullable=False)  # linkedin, internshala, naukri, all
    external_job_id = db.Column(db.String(100))  # ID from the platform
    status = db.Column(db.String(20), default='draft')
    is_featured = db.Column(db.Boolean, default=False)
    views_count = db.Column(db.Integer, default=0)
    applications_count = db.Column(db.Integer, default=0)
    posted_at = db.Column(db.DateTime)
    expires_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Foreign keys
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'))
    template_id = db.Column(db.Integer, db.ForeignKey('job_templates.id'))
    
    # Relationships
    applicants = db.relationship('Applicant', backref='job', lazy='dynamic', cascade='all, delete-orphan')
    automation_tasks = db.relationship('AutomationTask', backref='job', lazy='dynamic')
    
    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'requirements': self.requirements,
            'responsibilities': self.responsibilities,
            'location': self.location,
            'job_type': self.job_type,
            'experience_level': self.experience_level,
            'salary_range': f"{self.salary_min}-{self.salary_max} {self.salary_currency}" if self.salary_min and self.salary_max else None,
            'platform': self.platform,
            'external_job_id': self.external_job_id,
            'status': self.status,
            'views_count': self.views_count,
            'applications_count': self.applications_count,
            'posted_at': self.posted_at.isoformat() if self.posted_at else None,
            'expires_at': self.expires_at.isoformat() if self.expires_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'company': self.company.to_dict() if self.company else None
        }

class Applicant(db.Model):
    """Job applicant model"""
    __tablename__ = 'applicants'
    
    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20))
    resume_url = db.Column(db.String(500))
    cover_letter = db.Column(db.Text)
    portfolio_url = db.Column(db.String(500))
    linkedin_url = db.Column(db.String(500))
    source = db.Column(db.String(50))  # platform where they applied
    external_applicant_id = db.Column(db.String(100))  # ID from the platform
    status = db.Column(db.String(20), default='new')
    rating = db.Column(db.Integer)  # 1-5 rating
    notes = db.Column(db.Text)
    applied_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_updated = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Foreign keys
    job_id = db.Column(db.Integer, db.ForeignKey('job_postings.id'), nullable=False)
    
    # Parsed resume data
    skills = db.Column(db.Text)  # JSON array
    experience_years = db.Column(db.Float)
    education = db.Column(db.Text)  # JSON
    
    def to_dict(self):
        return {
            'id': self.id,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'email': self.email,
            'phone': self.phone,
            'status': self.status,
            'source': self.source,
            'rating': self.rating,
            'applied_at': self.applied_at.isoformat() if self.applied_at else None,
            'skills': json.loads(self.skills) if self.skills else [],
            'experience_years': self.experience_years,
            'job_title': self.job.title if self.job else None
        }

class PlatformCredential(db.Model):
    """Platform credentials model (encrypted)"""
    __tablename__ = 'platform_credentials'
    
    id = db.Column(db.Integer, primary_key=True)
    platform = db.Column(db.String(50), nullable=False)  # linkedin, internshala, naukri
    email = db.Column(db.String(120), nullable=False)
    password_encrypted = db.Column(db.Text, nullable=False)
    chrome_profile = db.Column(db.String(50))
    is_active = db.Column(db.Boolean, default=True)
    last_used = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Foreign keys
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    def to_dict(self):
        return {
            'id': self.id,
            'platform': self.platform,
            'email': self.email,
            'chrome_profile': self.chrome_profile,
            'is_active': self.is_active,
            'last_used': self.last_used.isoformat() if self.last_used else None
        }

class JobTemplate(db.Model):
    """Job posting templates"""
    __tablename__ = 'job_templates'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    title_template = db.Column(db.String(200))
    description_template = db.Column(db.Text)
    requirements_template = db.Column(db.Text)
    is_default = db.Column(db.Boolean, default=False)
    is_system = db.Column(db.Boolean, default=False)  # System templates can't be deleted
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Foreign keys
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    # Relationships
    job_postings = db.relationship('JobPosting', backref='template', lazy='dynamic')
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'title_template': self.title_template,
            'description_template': self.description_template,
            'requirements_template': self.requirements_template,
            'is_default': self.is_default,
            'is_system': self.is_system,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class AutomationTask(db.Model):
    """Automation task tracking"""
    __tablename__ = 'automation_tasks'
    
    id = db.Column(db.Integer, primary_key=True)
    task_type = db.Column(db.String(50), nullable=False)  # post_job, invite_applicants, etc.
    platform = db.Column(db.String(50), nullable=False)
    status = db.Column(db.String(20), default='pending')
    result = db.Column(db.Text)  # JSON result data
    error_message = db.Column(db.Text)
    logs = db.Column(db.Text)  # JSON array of log messages
    started_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Foreign keys
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    job_id = db.Column(db.Integer, db.ForeignKey('job_postings.id'))
    
    def to_dict(self):
        return {
            'id': self.id,
            'task_type': self.task_type,
            'platform': self.platform,
            'status': self.status,
            'result': json.loads(self.result) if self.result else None,
            'error_message': self.error_message,
            'logs': json.loads(self.logs) if self.logs else [],
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class ScheduledJob(db.Model):
    """Scheduled automation jobs"""
    __tablename__ = 'scheduled_jobs'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    task_type = db.Column(db.String(50), nullable=False)
    platform = db.Column(db.String(50), nullable=False)
    cron_expression = db.Column(db.String(100))  # e.g., "0 9 * * *" for daily at 9am
    is_recurring = db.Column(db.Boolean, default=True)
    status = db.Column(db.String(20), default='active')  # active, paused, completed
    next_run_at = db.Column(db.DateTime)
    last_run_at = db.Column(db.DateTime)
    run_count = db.Column(db.Integer, default=0)
    max_runs = db.Column(db.Integer)  # null for unlimited
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Foreign keys
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    job_posting_id = db.Column(db.Integer, db.ForeignKey('job_postings.id'))
    
    # Configuration
    config_json = db.Column(db.Text)  # JSON configuration for the task
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'task_type': self.task_type,
            'platform': self.platform,
            'cron_expression': self.cron_expression,
            'is_recurring': self.is_recurring,
            'status': self.status,
            'next_run_at': self.next_run_at.isoformat() if self.next_run_at else None,
            'last_run_at': self.last_run_at.isoformat() if self.last_run_at else None,
            'run_count': self.run_count,
            'max_runs': self.max_runs
        }

class Notification(db.Model):
    """User notifications"""
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    notification_type = db.Column(db.String(50))  # info, success, warning, error
    is_read = db.Column(db.Boolean, default=False)
    link_url = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Foreign keys
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'message': self.message,
            'notification_type': self.notification_type,
            'is_read': self.is_read,
            'link_url': self.link_url,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class Analytics(db.Model):
    """Analytics data for dashboard"""
    __tablename__ = 'analytics'
    
    id = db.Column(db.Integer, primary_key=True)
    metric_name = db.Column(db.String(50), nullable=False)
    metric_value = db.Column(db.Float, nullable=False)
    platform = db.Column(db.String(50))
    date = db.Column(db.Date, nullable=False)
    
    # Foreign keys
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'metric_name', 'platform', 'date', name='unique_analytics'),)
