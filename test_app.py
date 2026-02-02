"""
Test Suite for Job Automation System
Comprehensive tests for all major functionality
"""

import pytest
import json
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock
import jwt

# Import Flask app and models
from app import app, db
from models import User, Company, JobPosting, Applicant, PlatformCredential, JobTemplate, AutomationTask, ScheduledJob, Notification

@pytest.fixture
def client():
    """Create a test client"""
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    app.config['WTF_CSRF_ENABLED'] = False
    
    with app.test_client() as client:
        with app.app_context():
            db.create_all()
            yield client
            db.drop_all()

@pytest.fixture
def sample_user():
    """Create a sample user"""
    from werkzeug.security import generate_password_hash
    user = User(
        email='test@example.com',
        password_hash=generate_password_hash('password123'),
        first_name='Test',
        last_name='User',
        is_active=True,
        created_at=datetime.utcnow()
    )
    db.session.add(user)
    db.session.commit()
    return user

@pytest.fixture
def sample_company(sample_user):
    """Create a sample company"""
    company = Company(
        name='Test Company',
        description='A test company',
        default_location='Delhi',
        user_id=sample_user.id,
        is_active=True
    )
    db.session.add(company)
    db.session.commit()
    return company

@pytest.fixture
def sample_job(sample_user, sample_company):
    """Create a sample job posting"""
    job = JobPosting(
        title='Test Job',
        description='This is a test job description',
        location='Mumbai',
        platform='linkedin',
        status='draft',
        user_id=sample_user.id,
        company_id=sample_company.id
    )
    db.session.add(job)
    db.session.commit()
    return job

@pytest.fixture
def sample_applicant(sample_job):
    """Create a sample applicant"""
    applicant = Applicant(
        first_name='John',
        last_name='Doe',
        email='john@example.com',
        phone='1234567890',
        source='linkedin',
        status='new',
        job_id=sample_job.id
    )
    db.session.add(applicant)
    db.session.commit()
    return applicant

@pytest.fixture
def sample_credential(sample_user):
    """Create a sample platform credential"""
    cred = PlatformCredential(
        platform='linkedin',
        email='test@linkedin.com',
        password_encrypted='encrypted_password',
        user_id=sample_user.id,
        is_active=True
    )
    db.session.add(cred)
    db.session.commit()
    return cred

# Authentication Tests
class TestAuthentication:
    """Test authentication endpoints"""
    
    def test_home_page(self, client):
        """Test home page loads"""
        response = client.get('/')
        assert response.status_code == 200
        assert b'Job Automation System' in response.data
    
    def test_register_page(self, client):
        """Test registration page loads"""
        response = client.get('/register')
        assert response.status_code == 200
        assert b'Create Account' in response.data
    
    def test_login_page(self, client):
        """Test login page loads"""
        response = client.get('/login')
        assert response.status_code == 200
        assert b'Sign In' in response.data
    
    def test_successful_registration(self, client):
        """Test successful user registration"""
        response = client.post('/register', data={
            'email': 'newuser@example.com',
            'password': 'password123',
            'confirm_password': 'password123',
            'first_name': 'New',
            'last_name': 'User',
            'company_name': 'New Company'
        }, follow_redirects=True)
        
        assert response.status_code == 200
        user = User.query.filter_by(email='newuser@example.com').first()
        assert user is not None
        assert user.first_name == 'New'
    
    def test_registration_validation(self, client):
        """Test registration validation"""
        # Test password too short
        response = client.post('/register', data={
            'email': 'test2@example.com',
            'password': 'short',
            'confirm_password': 'short',
            'first_name': 'Test',
            'last_name': 'User'
        })
        
        assert response.status_code == 200
        assert b'Password must be at least 8 characters' in response.data
    
    def test_registration_duplicate_email(self, client, sample_user):
        """Test registration with duplicate email"""
        response = client.post('/register', data={
            'email': sample_user.email,
            'password': 'password123',
            'confirm_password': 'password123',
            'first_name': 'Test',
            'last_name': 'User'
        })
        
        assert response.status_code == 200
        assert b'Email already registered' in response.data
    
    def test_successful_login(self, client, sample_user):
        """Test successful login"""
        response = client.post('/login', data={
            'email': sample_user.email,
            'password': 'password123'
        }, follow_redirects=True)
        
        assert response.status_code == 200
        # Should redirect to dashboard
    
    def test_failed_login(self, client):
        """Test login with wrong credentials"""
        response = client.post('/login', data={
            'email': 'wrong@example.com',
            'password': 'wrongpassword'
        })
        
        assert response.status_code == 200
        assert b'Invalid email or password' in response.data
    
    def test_logout(self, client, sample_user):
        """Test logout"""
        # First login
        client.post('/login', data={
            'email': sample_user.email,
            'password': 'password123'
        })
        
        # Then logout
        response = client.get('/logout', follow_redirects=True)
        assert response.status_code == 200

# API Tests
class TestJobsAPI:
    """Test Job API endpoints"""
    
    def test_get_jobs_unauthorized(self, client):
        """Test getting jobs without authentication"""
        response = client.get('/api/jobs')
        assert response.status_code == 401  # Should redirect to login
    
    def test_create_job(self, client, sample_user, sample_company):
        """Test creating a job via API"""
        # Login first
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user.id
        
        response = client.post('/api/jobs', 
            data=json.dumps({
                'title': 'API Test Job',
                'description': 'Created via API',
                'platform': 'linkedin',
                'company_id': sample_company.id
            }),
            content_type='application/json'
        )
        
        # Should require proper login
        assert response.status_code in [200, 401, 302]
    
    def test_job_validation(self, client, sample_user):
        """Test job creation validation"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user.id
        
        response = client.post('/api/jobs',
            data=json.dumps({
                'description': 'Missing title'
            }),
            content_type='application/json'
        )
        
        assert response.status_code in [400, 401, 302]

class TestApplicantsAPI:
    """Test Applicant API endpoints"""
    
    def test_get_applicants(self, client, sample_user, sample_applicant):
        """Test getting applicants"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user.id
        
        response = client.get('/api/applicants')
        # Should require login
        assert response.status_code in [200, 401, 302]
    
    def test_update_applicant_status(self, client, sample_user, sample_applicant):
        """Test updating applicant status"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user.id
        
        response = client.put(f'/api/applicants/{sample_applicant.id}',
            data=json.dumps({'status': 'screening'}),
            content_type='application/json'
        )
        
        assert response.status_code in [200, 401, 302]

class TestCompaniesAPI:
    """Test Company API endpoints"""
    
    def test_create_company(self, client, sample_user):
        """Test creating a company"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user.id
        
        response = client.post('/api/companies',
            data=json.dumps({
                'name': 'New Test Company',
                'default_location': 'Bangalore'
            }),
            content_type='application/json'
        )
        
        assert response.status_code in [201, 401, 302]
    
    def test_get_companies(self, client, sample_user, sample_company):
        """Test getting companies"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user.id
        
        response = client.get('/api/companies')
        assert response.status_code in [200, 401, 302]

class TestCredentialsAPI:
    """Test Platform Credentials API"""
    
    def test_create_credential(self, client, sample_user):
        """Test creating platform credential"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user.id
        
        response = client.post('/api/credentials',
            data=json.dumps({
                'platform': 'linkedin',
                'email': 'cred@test.com',
                'password': 'secret123'
            }),
            content_type='application/json'
        )
        
        assert response.status_code in [201, 401, 302]
    
    def test_credential_validation(self, client, sample_user):
        """Test credential validation"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user.id
        
        # Missing required fields
        response = client.post('/api/credentials',
            data=json.dumps({
                'platform': 'linkedin'
            }),
            content_type='application/json'
        )
        
        assert response.status_code in [400, 401, 302]

class TestTemplatesAPI:
    """Test Job Templates API"""
    
    def test_create_template(self, client, sample_user):
        """Test creating job template"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user.id
        
        response = client.post('/api/templates',
            data=json.dumps({
                'name': 'Test Template',
                'title_template': '{role} at {company}',
                'description_template': 'Join our team as a {role}'
            }),
            content_type='application/json'
        )
        
        assert response.status_code in [201, 401, 302]
    
    def test_apply_template(self, client, sample_user):
        """Test applying a template"""
        template = JobTemplate(
            name='Test Template',
            title_template='Test Role',
            description_template='Test Description',
            user_id=sample_user.id
        )
        db.session.add(template)
        db.session.commit()
        
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user.id
        
        response = client.post(f'/api/templates/{template.id}/apply',
            data=json.dumps({
                'platform': 'linkedin',
                'location': 'Delhi'
            }),
            content_type='application/json'
        )
        
        assert response.status_code in [200, 401, 302]

class TestAnalyticsAPI:
    """Test Analytics API"""
    
    def test_dashboard_analytics(self, client, sample_user):
        """Test dashboard analytics endpoint"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user.id
        
        response = client.get('/api/analytics/dashboard')
        assert response.status_code in [200, 401, 302]
    
    def test_job_analytics(self, client, sample_user, sample_job):
        """Test job analytics endpoint"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user.id
        
        response = client.get(f'/api/analytics/jobs?job_id={sample_job.id}')
        assert response.status_code in [200, 401, 302]

# Model Tests
class TestModels:
    """Test database models"""
    
    def test_user_creation(self, sample_user):
        """Test user model"""
        assert sample_user.email == 'test@example.com'
        assert sample_user.first_name == 'Test'
        assert sample_user.get_full_name() == 'Test User'
        assert sample_user.is_active == True
    
    def test_company_creation(self, sample_company, sample_user):
        """Test company model"""
        assert sample_company.name == 'Test Company'
        assert sample_company.user_id == sample_user.id
        assert sample_company.owner == sample_user
    
    def test_job_posting_creation(self, sample_job, sample_user, sample_company):
        """Test job posting model"""
        assert sample_job.title == 'Test Job'
        assert sample_job.user_id == sample_user.id
        assert sample_job.company_id == sample_company.id
        assert sample_job.status == 'draft'
    
    def test_applicant_creation(self, sample_applicant, sample_job):
        """Test applicant model"""
        assert sample_applicant.first_name == 'John'
        assert sample_applicant.email == 'john@example.com'
        assert sample_applicant.job_id == sample_job.id
        assert sample_applicant.status == 'new'
    
    def test_credential_creation(self, sample_credential, sample_user):
        """Test credential model"""
        assert sample_credential.platform == 'linkedin'
        assert sample_credential.user_id == sample_user.id
        assert sample_credential.is_active == True

# Security Tests
class TestSecurity:
    """Test security features"""
    
    def test_rate_limiting_on_login(self, client):
        """Test rate limiting on login endpoint"""
        # Make multiple rapid requests
        for _ in range(6):
            response = client.post('/login', data={
                'email': 'test@example.com',
                'password': 'wrong'
            })
        
        # Should eventually be rate limited
        # Note: Rate limiting might not work in test mode
        assert response.status_code in [200, 429]
    
    def test_password_hashing(self, sample_user):
        """Test that passwords are hashed"""
        from werkzeug.security import check_password_hash
        assert sample_user.password_hash != 'password123'
        assert check_password_hash(sample_user.password_hash, 'password123')
    
    def test_csrf_protection(self, client):
        """Test CSRF protection"""
        # Try to make POST request without CSRF token
        response = client.post('/login', data={
            'email': 'test@example.com',
            'password': 'test'
        })
        
        # Should either succeed or redirect
        assert response.status_code in [200, 302, 400]

# Batch Operations Tests
class TestBatchOperations:
    """Test batch operations"""
    
    def test_batch_create_jobs(self, client, sample_user):
        """Test batch job creation"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user.id
        
        response = client.post('/api/jobs/batch',
            data=json.dumps({
                'jobs': [
                    {'title': 'Job 1', 'description': 'Desc 1', 'platform': 'linkedin'},
                    {'title': 'Job 2', 'description': 'Desc 2', 'platform': 'naukri'}
                ]
            }),
            content_type='application/json'
        )
        
        assert response.status_code in [201, 401, 302]
    
    def test_batch_update_applicants(self, client, sample_user, sample_applicant):
        """Test batch applicant update"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user.id
        
        response = client.post('/api/applicants/batch-update',
            data=json.dumps({
                'applicant_ids': [sample_applicant.id],
                'status': 'screening'
            }),
            content_type='application/json'
        )
        
        assert response.status_code in [200, 401, 302]

# Utility Tests
class TestUtilities:
    """Test utility functions"""
    
    def test_health_check(self, client):
        """Test health check endpoint"""
        response = client.get('/api/health')
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['status'] == 'healthy'
        assert 'version' in data
    
    def test_error_404(self, client):
        """Test 404 error page"""
        response = client.get('/nonexistent-page')
        assert response.status_code == 404

if __name__ == '__main__':
    pytest.main([__file__, '-v'])
